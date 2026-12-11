#!/usr/bin/env python3
"""Provision Routewacht's dedicated Cloudflare resources. Run only on a trusted runner."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import urllib.request

ROOT=Path(__file__).resolve().parent
NAME="routewacht-public"
def required(name):
    value=os.environ.get(name,"").strip()
    if not value:
        raise RuntimeError(f"Missing setting: {name}")
    return value

def provision():
    token=required("CLOUDFLARE_API_TOKEN")
    account=required("CLOUDFLARE_ACCOUNT_ID")
    if not re.fullmatch(r"[a-fA-F0-9]{32}",account):
        raise RuntimeError("Invalid Cloudflare account ID")
    secret_values={k:required(k) for k in ("BREVO_API_KEY","SENDER_EMAIL","SCAN_KEY","RATE_KEY")}
    if len(secret_values["SCAN_KEY"])<32 or len(secret_values["RATE_KEY"])<32 or secret_values["SCAN_KEY"]==secret_values["RATE_KEY"]:
        raise RuntimeError("Use two distinct strong random keys")
    def cf(path,body=None):
        data=json.dumps(body).encode() if body is not None else None
        req=urllib.request.Request("https://api.cloudflare.com/client/v4/accounts/"+account+path,data=data,headers={"Authorization":"Bearer "+token,"Content-Type":"application/json"})
        try:
            with urllib.request.urlopen(req,timeout=60) as response:
                result=json.load(response)
            if not result.get("success"):
                raise RuntimeError()
            return result
        except Exception:
            raise RuntimeError("Cloudflare API failed at "+path.split("?")[0]+" (details suppressed)") from None
    def list_all(path):
        result=[]
        for page in range(1,101):
            resp=cf(path+("?" if "?" not in path else "&")+f"page={page}&per_page=50")
            rows=resp["result"]
            result.extend(rows)
            info=resp.get("result_info") or {}
            if page>=info.get("total_pages",page if len(rows)<50 else page+1):
                return result
        raise RuntimeError("Resource listing too large")
    subdomain=cf("/workers/subdomain")["result"]["subdomain"]
    if not re.fullmatch(r"[a-z0-9-]+",subdomain):
        raise RuntimeError("Enable your workers.dev subdomain first")
    databases=[d for d in list_all("/d1/database") if d["name"]==NAME]
    if len(databases)>1:
        raise RuntimeError("Ambiguous D1 database")
    db=databases[0] if databases else cf("/d1/database",{"name":NAME})["result"]
    widgets=[w for w in list_all("/challenges/widgets") if w["name"]==NAME]
    if len(widgets)>1:
        raise RuntimeError("Ambiguous Turnstile widget")
    widget=cf("/challenges/widgets/"+widgets[0]["sitekey"])["result"] if widgets else cf("/challenges/widgets",{"name":NAME,"domains":["paltenburg.github.io"],"mode":"managed"})["result"]
    if widget.get("mode")!="managed" or "paltenburg.github.io" not in widget.get("domains",[]):
        raise RuntimeError("Existing widget has incompatible settings")
    secret_values["TURNSTILE_SECRET"]=widget["secret"]
    # Temp directory outside repo: never commit configuration containing secrets.
    with tempfile.TemporaryDirectory() as td:
        temp=Path(td)
        config=temp/"wrangler.json"
        config.write_text(json.dumps({"name":NAME,"main":str(ROOT/"worker.mjs"),"compatibility_date":"2026-01-01","workers_dev":True,"observability":{"enabled":False},"d1_databases":[{"binding":"DB","database_name":NAME,"database_id":db["uuid"]}]}))
        secrets=temp/"secrets.json"
        fd=os.open(secrets,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"w") as f:
            json.dump(secret_values,f)
        def wrangler(*args):
            # Wrangler output could contain private infrastructure details.
            result=subprocess.run(["npx","--yes","wrangler@4",*args,"--config",str(config)],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=False)
            if result.returncode:
                raise RuntimeError("Wrangler failed: "+args[0]+" (details suppressed)")
        wrangler("d1","execute",NAME,"--remote","--file",str(ROOT/"schema.sql"))
        wrangler("deploy","--secrets-file",str(secrets))
    api=f"https://{NAME}.{subdomain}.workers.dev"
    with urllib.request.urlopen(api+"/health",timeout=30) as resp:
        if not json.load(resp).get("ok"):
            raise RuntimeError("Worker health check failed")
    # Keep a first deployment disabled until a real email and privacy review pass.
    path=ROOT.parent/"service.json"
    previous=json.loads(path.read_text())
    if previous.get("enabled") and (previous.get("api")!=api or previous.get("siteKey")!=widget["sitekey"]):
        raise RuntimeError("Refusing to replace an active service endpoint")
    path.write_text(json.dumps({"enabled":bool(previous.get("enabled")),"api":api,"siteKey":widget["sitekey"]},indent=2)+"\n")
    print("Cloudflare resources provisioned. Endpoint health check passed. Verify actual delivery before enabling.")

if __name__=="__main__":
    provision()
