// No browser, shell or credential output. Checks configured local reverse-proxy Host.
const origin=process.env.JINGJING_DEMO_ORIGIN??`http://127.0.0.1:${process.env.JINGJING_DEMO_PORT??4280}`;
try{
 const response=await fetch(`http://127.0.0.1:${process.env.JINGJING_DEMO_PORT??4280}/health/ready`,{headers:{Host:new URL(origin).host},signal:AbortSignal.timeout(5000)});
 const data=await response.json();console.log(JSON.stringify({ready:response.ok,status:data.status,reason:data.reason??null,scope:data.scope}));if(!response.ok)process.exitCode=1;
}catch{console.log(JSON.stringify({ready:false,reason:'DEMO_UNREACHABLE'}));process.exitCode=1;}
