// Copyright 2026 The Eigenius Authors. Adapted under Apache-2.0.
// Dispatch only fixed verifier code. The proposition and proof are resolved in
// the same kernel execution context used to encode the resulting judgement.
use std::{io::Write, process::{Command, Stdio}, sync::Arc};
use eigenius_kernel::{
    context::ExecutionContext, institution::{error::InstitutionError, runtime::{Institution,QueryOutcome}},
    nbe::{term::Exp,val::Val}, ontology::{iri::Iri,resource::{Resource,Value},well_known as wk},
    program::eigentt_type_mirror::decode_type, server::helpers::{millis_to_iso8601,now_millis},
};
use sha2::{Digest, Sha256};
use serde_json::json;

const NS: &str = "urn:eigenius:prolog:";
fn iri(s: &str) -> Iri { Iri::parse(s).expect("static IRI") }
fn field<'a>(r: &'a Resource, name: &str) -> Result<&'a str, InstitutionError> {
    r.get(&iri(&format!("{NS}{name}"))).and_then(Value::as_str)
        .ok_or_else(|| InstitutionError::MissingDependency(format!("missing_premise: {name}")))
}
fn resolve(r: &Resource, name: &str, ctx: &ExecutionContext) -> Result<Arc<Resource>, InstitutionError> {
    let id = match r.get(&iri(&format!("{NS}{name}"))) {
        Some(Value::String(s)) => Iri::parse(s).map_err(fault)?,
        Some(Value::Embedded(resource)) => resource.id().cloned().ok_or_else(||fault("missing_premise: anonymous reference"))?,
        _ => return Err(fault(format!("missing_premise: {name}"))),
    };
    ctx.head().resolve(&id).ok_or_else(|| InstitutionError::MissingDependency(format!("missing_premise: {id}")))
}
fn fault(e: impl std::fmt::Display) -> InstitutionError { InstitutionError::ComputationFailed(e.to_string()) }
pub struct Checker(Iri);
impl Checker { pub fn new() -> Self { Self(iri("urn:eigenius:prolog:institution")) } }
impl Institution for Checker {
    fn institution_iri(&self)-> &Iri { &self.0 }
    fn extract_typed(&self,p:&Iri,r:&Resource,c:&ExecutionContext)->Result<Val,InstitutionError>{
        if p.as_str()!="urn:eigenius:prolog:extract" {return Err(InstitutionError::NotImplemented(p.to_string()))}
        let payload=resolve(r,"proof_payload",c)?;
        let mut wrapper=Resource::new_embedded();
        wrapper.set(iri(wk::STRING),Value::String(field(&payload,"payload_bytes")?.into()));
        Ok(Val::ResourceVal(Box::new(wrapper)))
    }
    fn reify(&self,p:&Iri,_:&Val,_:&ExecutionContext)->Result<Resource,InstitutionError>{Err(InstitutionError::NotImplemented(p.to_string()))}
    fn query(&self,p:&Iri,r:&Resource,c:&ExecutionContext)->Result<QueryOutcome,InstitutionError>{
        if p.as_str()!="urn:eigenius:prolog:check" { return Err(InstitutionError::NotImplemented(p.to_string())) }
        let claim=resolve(r,"claim_iri",c)?;
        let payload=resolve(r,"proof_payload",c)?;
        let prop=claim.get(&iri(wk::PROPOSITION)).ok_or_else(|| fault("missing_premise: proposition"))?;
        let exp=decode_type(prop,c.head()).map_err(|e| fault(format!("unsupported: {e:?}")))?;
        let doc=eigenius_kernel::ontology::eigon_json::serialize_resource(&claim);
        let bytes=field(&payload,"payload_bytes")?;
        if bytes.len()>65536 {return Err(fault("budget_exhausted"))}
        let proof:serde_json::Value=serde_json::from_str(bytes).map_err(fault)?;
        let mut premises = Vec::new();
        if let Some(refs) = proof.get("premises") {
            use eigenius_kernel::{
                layer::lookup_chain_witness, witness::{WitnessCategory, WitnessKey},
                program::eigentt_type_mirror::CodecNames,
            };
            let refs = refs.as_array().ok_or_else(|| fault("invalid_proof: premises"))?;
            if refs.len()>32 { return Err(fault("budget_exhausted")) }
            for reference in refs {
                let id=Iri::parse(reference.as_str().ok_or_else(||fault("invalid_premise"))?).map_err(fault)?;
                let premise=c.head().resolve(&id).ok_or_else(||fault(format!("missing_premise: {id}")))?;
                let value=premise.get(&iri(wk::PROPOSITION)).ok_or_else(||fault("missing_premise: proposition"))?;
                let exp=decode_type(value,c.head()).map_err(|e|fault(format!("unsupported: {e:?}")))?;
                let key=WitnessKey::from_exp(WitnessCategory::Verified,id.clone(),&exp,&CodecNames::from_layer(c.head()))
                    .map_err(|e|fault(format!("unsupported: {e:?}")))?;
                if !lookup_chain_witness(c.head(),&key) { return Err(fault(format!("missing_premise: no verified witness for {id}"))) }
                premises.push(eigenius_kernel::ontology::eigon_json::serialize_resource(&premise)[wk::PROPOSITION].clone());
            }
        }
        let request=json!({"goal":doc[wk::PROPOSITION],"premises":premises,"proof":proof});
        let mut proc=Command::new("/usr/bin/timeout").args(["8","/usr/bin/python3","-I","/opt/proof/adapter.py"])
            .stdin(Stdio::piped()).stdout(Stdio::piped()).spawn().map_err(fault)?;
        proc.stdin.take().unwrap().write_all(&serde_json::to_vec(&request).map_err(fault)?).map_err(fault)?;
        let result=proc.wait_with_output().map_err(fault)?;
        if result.status.code()==Some(124) {return Err(fault("budget_exhausted"))}
        if !result.status.success(){return Err(fault("checker_unavailable"))}
        let reply:serde_json::Value=serde_json::from_slice(&result.stdout).map_err(fault)?;
        if reply["status"]!="checked" {return Ok(QueryOutcome::from_output(verdict_resource(wk::VERDICT_FAILS,Some(&reply.to_string()))))}
        let mut outcome=QueryOutcome::from_output(verdict_resource(wk::VERDICT_HOLDS,None));
        let identity=format!("{}; payload={:x}; layer={:?}",reply["checker"],Sha256::digest(bytes.as_bytes()),c.head().id());
        let trace=verification_trace(r,&payload,claim.id().ok_or_else(||fault("missing claim ID"))?,&exp,"goal",&[],c.head(),identity)?
            .ok_or_else(||fault("missing proof ID"))?;
        outcome.derivations.push(trace);
        Ok(outcome)
    }
}
#[allow(clippy::result_large_err)]
fn verification_trace(
    term: &Resource,
    payload: &Resource,
    claim_iri: &Iri,
    proposition: &Exp,
    target_name: &str,
    permitted_axioms: &[String],
    layer: &Arc<eigenius_kernel::layer::Layer>,
    identity: String,
) -> Result<Option<Resource>, InstitutionError> {
    use eigenius_kernel::program::eigentt_type_mirror::{
        encode_judgement, encode_type, CodecNames,
    };

    let Some(term_iri) = term.id() else {
        return Ok(None);
    };
    let proof_term_iri = payload.id().unwrap_or(term_iri);
    let Ok(trace_iri) = Iri::parse(&format!("{term_iri}:verification")) else {
        return Ok(None);
    };

    let names = CodecNames::from_layer(layer);
    let encode_err = |what: &str, e: String| {
        InstitutionError::ComputationFailed(format!(
            "the proof checked out, but its {what} would not encode, so the result could not be \
             written to the chain: {e}"
        ))
    };
    let checked = encode_type(&Exp::Checked(proof_term_iri.clone()), &names)
        .map_err(|e| encode_err("checked-term reference", format!("{e:?}")))?;
    let prop = encode_type(proposition, &names)
        .map_err(|e| encode_err("proposition", format!("{e:?}")))?;
    let judgement = encode_judgement("urn:eigenius:eigentt:logic_prolog", &checked, &prop, &names)
        .map_err(|e| encode_err("judgement", format!("{e:?}")))?;

    let identity_kind = "source_pin";

    let mut trace = Resource::new(trace_iri);
    trace.set(
        Iri::parse(wk::IS_A).expect("well-known IRI"),
        Value::Array(vec![Value::String(wk::VERIFICATION_TRACE.to_string())]),
    );
    trace.set(
        Iri::parse(wk::REFLECTION_RESOURCE).expect("well-known IRI"),
        Value::iri(claim_iri),
    );
    trace.set(
        Iri::parse(wk::PROV_JUDGEMENT).expect("well-known IRI"),
        judgement,
    );
    trace.set(
        Iri::parse(wk::PROOF_SYSTEM).expect("well-known IRI"),
        Value::String("iso-prolog".to_string()),
    );
    trace.set(
        Iri::parse(wk::PROOF_TERM).expect("well-known IRI"),
        Value::String(proof_term_iri.as_str().to_string()),
    );
    trace.set(
        Iri::parse(wk::CHECKED_DECLARATION).expect("well-known IRI"),
        Value::String(target_name.to_string()),
    );
    trace.set(
        Iri::parse(wk::PERMITTED_AXIOMS).expect("well-known IRI"),
        Value::Array(
            permitted_axioms
                .iter()
                .map(|a| Value::String(a.clone()))
                .collect(),
        ),
    );
    trace.set(
        Iri::parse(wk::CHECKER_IDENTITY_KIND).expect("well-known IRI"),
        Value::String(identity_kind.to_string()),
    );
    trace.set(
        Iri::parse(wk::CHECKER_IDENTITY).expect("well-known IRI"),
        Value::String(identity),
    );
    trace.set(
        Iri::parse(wk::TIMESTAMP).expect("well-known IRI"),
        Value::String(millis_to_iso8601(now_millis())),
    );
    Ok(Some(trace))
}

fn verdict_resource(ctor_name: &str, diagnostic: Option<&str>) -> Resource {
    let mut r = Resource::new_embedded();
    r.set(
        Iri::parse(wk::IS_A).expect("well-known IRI"),
        Value::Array(vec![Value::String(
            Iri::parse(wk::VERDICT)
                .expect("well-known IRI")
                .as_str()
                .to_string(),
        )]),
    );
    r.set(
        Iri::parse(wk::CTOR_NAME).expect("well-known IRI"),
        Value::String(ctor_name.to_string()),
    );
    if let Some(d) = diagnostic {
        r.set(
            Iri::parse("urn:eigenius:institution:diagnostic").expect("static IRI"),
            Value::String(d.to_string()),
        );
    }
    r
}
