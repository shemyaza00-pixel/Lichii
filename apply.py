import json, pathlib, hashlib, sys, difflib, subprocess
root=pathlib.Path(sys.argv[1]).resolve()
spec=json.loads(pathlib.Path(__file__).with_name("patches.json").read_text(encoding="utf-8"))
diff=[]
for name, item in spec.items():
    p=root/name
    raw=p.read_bytes()
    blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    assert blob==item["blob"], (name,blob,item["blob"])
    old=raw.decode("utf-8")
    content=old
    for change in item["changes"]:
        assert content.count(change["old"])==change["count"], (name,change["old"][:80],content.count(change["old"]))
        content=content.replace(change["old"],change["new"])
    assert content!=old, name
    p.write_bytes(content.encode("utf-8"))
    diff.extend(difflib.unified_diff(old.splitlines(True),content.splitlines(True),fromfile="a/"+name,tofile="b/"+name))
expected=set(spec)
changed=set(subprocess.check_output(["git","-C",str(root),"diff","--name-only"],text=True).splitlines())
assert changed==expected,(changed,expected)
pathlib.Path("native-fidelity.diff").write_text("".join(diff),encoding="utf-8")
print("Verified original blob IDs and applied changes:",sorted(changed))
