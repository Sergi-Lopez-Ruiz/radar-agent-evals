"""Optional, bounded read-only bridge to Sentry Explore. No session cookies or DSNs."""
import json, os, re
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPRedirectHandler, Request
from research import read, save, evidence, history

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

ARGS="gen_ai.tool.call.arguments"
RESULT="gen_ai.tool.call.result"
FIELDS=["radar.case",ARGS,RESULT]

def fetch(org,project,trace,token):
    if not (re.fullmatch("[a-z0-9-]+",org) and re.fullmatch("[0-9]+",project)
            and re.fullmatch("[a-f0-9]{32}",trace)):
        raise ValueError("Invalid resource")
    params=dict(dataset="spans",project=project,statsPeriod="14d",
                query="trace:"+trace+" span.op:gen_ai.execute_tool",
                field=["trace"]+["tag["+name+", string]" for name in FIELDS])
    url="https://sentry.io/api/0/organizations/"+org+"/events/?"+urlencode(params,doseq=True)
    req=Request(url,headers={"Authorization":"Bearer "+token},method="GET")
    with build_opener(NoRedirect()).open(req,timeout=15) as response:
        row,=json.loads(response.read(65536))["data"]
    if row["trace"]!=trace:
        raise ValueError("Unexpected trace")
    return [row.get(k,row.get("tag["+k+", string]")) for k in FIELDS]

def collect(selection,lookup):
    keys=selection["reply"]["requests"]
    if len(keys)!=3 or len(set(keys))!=3 or not set(keys)<=history().keys():
        raise ValueError("Selection out of bounds")
    observations={}
    for key in keys:
        case,args,result=lookup(key)
        if case!=key:
            raise ValueError("Case mismatch")
        text,=json.loads(args)
        obj=json.loads(result)
        observations[key]=[text,obj["after"],obj["parents"]] if key.startswith("F7-") else [text,obj["cues"],obj["sources"]]
    evidence(selection,observations)
    return observations

if __name__=="__main__":
    import argparse
    from pathlib import Path
    p=argparse.ArgumentParser()
    p.add_argument("selection",type=Path)
    p.add_argument("private_map",type=Path)
    p.add_argument("out",type=Path)
    a=p.parse_args()
    mapping=read(a.private_map)
    def lookup(key):
        return fetch(os.environ["SENTRY_ORG"],os.environ["SENTRY_PROJECT_ID"],mapping[key],
                     os.environ["SENTRY_AUTH_TOKEN"])
    save(a.out,collect(read(a.selection),lookup))
