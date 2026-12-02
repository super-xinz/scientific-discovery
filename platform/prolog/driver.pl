:- ensure_loaded(core).
:- initialization(main, main).
main :-
    current_prolog_flag(bounded,false),
    read_term(user_input, request(G,P,H), [syntax_errors(error)]),
    ground(G), ground(P), ground(H),
    catch(call_with_inference_limit(once(derive(P,H,G)),200000,Result),
          error(resource_error(_),_),Result=inference_limit_exceeded),
    (Result == inference_limit_exceeded -> write(budget_exhausted) ; write(checked)), !.
main :- write(invalid_proof).
