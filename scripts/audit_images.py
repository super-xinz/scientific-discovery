"""Read the actual release images, their filesystem members and compiled dependency lists."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tarfile


OLD = re.compile(r"(^|[/\\\s])(?:eigenius-lean(?:-runtime|-worker)?|lean(?:4|4export)?|lake|elan|nanoda(?:_lib)?)(?:$|[/\\\s.-])|\.lean$", re.I)


def capture(*args):
    return subprocess.check_output(args,text=True)


def audit(image, tree, out):
    label = image.split(":")[0].split("/")[-1]
    container = capture("docker","create",image).strip()
    names, rejected = [], []
    try:
        with subprocess.Popen(["docker","export",container],stdout=subprocess.PIPE) as proc:
            with tarfile.open(fileobj=proc.stdout,mode="r|*") as archive:
                for member in archive:
                    names.append(member.name)
                    if OLD.search(member.name):
                        rejected.append(member.name)
            if proc.wait():
                raise RuntimeError("image export failed")
    finally:
        subprocess.run(["docker","rm",container],check=True,stdout=subprocess.DEVNULL)
    deps = capture("docker","run","--rm","--entrypoint","cat",image,tree)
    (out/(label+"-cargo-tree.txt")).write_text(deps)
    rejected += [line for line in deps.splitlines() if OLD.search(line)]
    packages = capture("docker","run","--rm","--entrypoint","dpkg-query",image,"-W")
    (out/(label+"-packages.txt")).write_text(packages)
    rejected += [line for line in packages.splitlines() if OLD.search(line)]
    obj = json.loads(capture("docker","image","inspect",image))[0]
    return {"image":image,"id":obj["Id"],"entrypoint":obj["Config"]["Entrypoint"],
            "members":len(names),"names_sha256":hashlib.sha256("\n".join(sorted(names)).encode()).hexdigest(),
            "legacy_matches":rejected}


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    parser.add_argument("--tag",default="prolog")
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    rows=[audit("f-scientist-"+name+":"+args.tag,tree,args.out)
          for name,tree in [("kernel","/opt/dependency-tree"),("orchestrator","/opt/substrate-dependencies.txt")]]
    rows[0]["interpreter"]=capture("docker","run","--rm","--entrypoint","swipl",rows[0]["image"],"--version").strip()
    (args.out/"images.json").write_text(json.dumps(rows,indent=2)+"\n")
    raise SystemExit(any(row["legacy_matches"] for row in rows))
