"""Configure the isolated lab, run the real Jenkins build, and verify MySQL writes."""
from pathlib import Path
import os,sys,time,json,base64,secrets,subprocess,urllib.request,urllib.error,http.cookiejar
ROOT=Path(__file__).resolve().parents[1];os.chdir(ROOT)
EV=ROOT/'evidence';EV.mkdir(exist_ok=True)
PROFILE=os.environ.get('MINIKUBE_PROFILE','fg-final')
K=['minikube','-p',PROFILE,'kubectl','--','--context='+PROFILE,'-n','final-project']
PROCS=[]
def k(*args,check=True,display=True,input=None):
 r=subprocess.run(K+list(args),input=input,text=True,capture_output=True)
 if display:print('$ kubectl '+' '.join(args)+'\n'+r.stdout+r.stderr,flush=True)
 if check and r.returncode:raise RuntimeError(r.stderr)
 return r.stdout

def forward(service,local,remote):
 out=(EV/(service+'-forward.log')).open('w')
 p=subprocess.Popen(K+['port-forward','--address=127.0.0.1','service/'+service,f'{local}:{remote}'],stdout=out,stderr=subprocess.STDOUT)
 PROCS.append((p,out));return p

def request(base,path='',method='GET',data=None,user=None,password=None,opener=None,headers=None):
 hdr=dict(headers or {})
 if user is not None:hdr['Authorization']='Basic '+base64.b64encode((user+':'+password).encode()).decode()
 if isinstance(data,(dict,list)):data=json.dumps(data).encode();hdr['Content-Type']='application/json'
 elif isinstance(data,str):data=data.encode()
 req=urllib.request.Request(base+path,data=data,headers=hdr,method=method)
 res=(opener or urllib.request).open(req,timeout=30)
 body=res.read().decode();return body,dict(res.headers)

def wait_http(base,path,user=None,password=None,timeout=600):
 end=time.time()+timeout
 while time.time()<end:
  try:return request(base,path,user=user,password=password)
  except (OSError,urllib.error.URLError):time.sleep(3)
 raise RuntimeError('Timed out waiting for '+base+path)

try:
 existing=k('get','secret','final-credentials','-o','json',check=False,display=False)
 if existing:
  data=json.loads(existing)['data'];jp=base64.b64decode(data['jenkins-password']).decode();np=base64.b64decode(data['nexus-password']).decode()
 else:
  jp=secrets.token_urlsafe(24)
  np=k('exec','deployment/nexus','--','cat','/nexus-data/admin.password',display=False).strip()
  secret={'apiVersion':'v1','kind':'Secret','metadata':{'name':'final-credentials','namespace':'final-project'},'type':'Opaque','stringData':{'jenkins-password':jp,'nexus-password':np}}
  k('apply','-f','-',input=json.dumps(secret))
 credentials={'jenkins_username':'fernand','jenkins_password':jp,'nexus_username':'admin','nexus_password':np}
 c=ROOT/'.runtime/credentials.json';c.parent.mkdir(exist_ok=True);c.write_text(json.dumps(credentials,indent=2));c.chmod(0o600)
 k('apply','-f','jenkins-deployment.yaml')
 k('rollout','status','deployment/jenkins','--timeout=900s')
 forward('nexus',18481,8081);forward('jenkins',18483,8080)
 N='http://127.0.0.1:18481';J='http://127.0.0.1:18483'
 wait_http(N,'/service/rest/v1/status',user='admin',password=np)
 status,_=request(N,'/service/rest/v1/repositories',user='admin',password=np)
 (EV/'nexus-repositories.json').write_text(status)
 wait_http(J,'/api/json',user='fernand',password=jp)
 opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
 crumb=json.loads(request(J,'/crumbIssuer/api/json',user='fernand',password=jp,opener=opener)[0])
 hdr={crumb['crumbRequestField']:crumb['crumb']}
 _,headers=request(J,'/job/kubernetes-final/build',method='POST',data='',user='fernand',password=jp,opener=opener,headers=hdr)
 queue=headers.get('Location') or headers.get('location')
 if not queue:raise RuntimeError('Jenkins did not return its build queue URL')
 end=time.time()+1200;number=None
 while time.time()<end:
  queued=json.loads(request(queue,'api/json',user='fernand',password=jp,opener=opener)[0])
  if queued.get('cancelled'):raise RuntimeError('Jenkins build was cancelled')
  if queued.get('executable'):number=queued['executable']['number'];break
  time.sleep(3)
 if number is None:raise RuntimeError('Jenkins did not start the build')
 print('Jenkins build started:',number,flush=True)
 while time.time()<end:
  state=json.loads(request(J,f'/job/kubernetes-final/{number}/api/json',user='fernand',password=jp,opener=opener)[0])
  if not state.get('building'):
   log=request(J,f'/job/kubernetes-final/{number}/consoleText',user='fernand',password=jp,opener=opener)[0]
   (EV/'jenkins-console.txt').write_text(log)
   (EV/'jenkins-build.json').write_text(json.dumps(state,indent=2))
   print('Jenkins final result:',state.get('result'),flush=True)
   if state.get('result')!='SUCCESS':raise RuntimeError('Jenkins build failed; see evidence/jenkins-console.txt')
   break
  time.sleep(5)
 else:raise RuntimeError('Jenkins build timeout')
 stages=request(J,f'/job/kubernetes-final/{number}/wfapi/describe',user='fernand',password=jp,opener=opener)[0]
 (EV/'jenkins-stages.json').write_text(stages)
 version='1.0.'+str(number)
 artifact=f'/repository/maven-releases/com/fernand/final-webapp/{version}/final-webapp-{version}.jar'
 assets=request(N,'/service/rest/v1/search/assets?repository=maven-releases',user='admin',password=np)[0]
 (EV/'nexus-assets.json').write_text(assets)
 manifest=(ROOT/'webapp-deployment.yaml').read_text().replace("value: '1.0.1'",f"value: '{version}'")
 (ROOT/'.runtime/webapp-applied.yaml').write_text(manifest)
 k('apply','-f','-',input=manifest)
 k('rollout','status','deployment/webapp','--timeout=600s')
 forward('webapp',18480,8080)
 A='http://127.0.0.1:18480'
 wait_http(A,'/actuator/health')
 hello=request(A,'/')[0];health=json.loads(request(A,'/actuator/health')[0])
 message=json.loads(request(A,'/api/messages',method='POST',data={'content':'Fernand Gbodjo final project MySQL proof'})[0])
 listing=json.loads(request(A,'/api/messages')[0])
 assert health['status']=='UP'
 assert any(x['id']==message['id'] and x['content']==message['content'] for x in listing)
 query='MYSQL_PWD="$MYSQL_PASSWORD" mysql --protocol=TCP -h 127.0.0.1 -u "$MYSQL_USER" "$MYSQL_DATABASE" -e "SELECT id, content FROM messages ORDER BY id;"'
 sql=k('exec','deployment/mysql','--','sh','-c',query)
 assert message['content'] in sql
 (EV/'mysql-query.txt').write_text(sql)
 proof={'greeting':hello,'health':health,'created_message':message,'messages':listing,'artifact_version':version,'jenkins_build':number,'pipeline_result':'SUCCESS'}
 (EV/'webapp-proof.json').write_text(json.dumps(proof,indent=2))
 print(json.dumps(proof,indent=2),flush=True)
 for resource in ['configmaps','deployments','services','pods','pv','pvc']:
  out=k('get',resource,'-o','wide');(EV/(resource+'.txt')).write_text(out)
 print('PASS: pipeline, Nexus artifact, application health, and direct MySQL row verification.',flush=True)
finally:
 for p,f in PROCS:
  p.terminate()
  try:p.wait(timeout=10)
  except subprocess.TimeoutExpired:p.kill()
  f.close()
