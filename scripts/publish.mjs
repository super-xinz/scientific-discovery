import {readFile} from 'node:fs/promises';
import {resolve,join} from 'node:path';
import {pathToFileURL} from 'node:url';
const [upstream,file]=process.argv.slice(2);
const sdk=await import(pathToFileURL(resolve(upstream,'clients/eigenius-ts/src/notebook.ts')));
const nb=JSON.parse(await readFile(file,'utf8'));
const {notebookIri,resources}=await sdk.notebookJsonToResources(nb);
const response=await fetch((process.env.EIGENIUS_URL??'http://127.0.0.1:18189')+'/mcp',{
  method:'POST',headers:{'Content-Type':'application/json',Accept:'application/json, text/event-stream'},
  body:JSON.stringify({jsonrpc:'2.0',id:1,method:'tools/call',params:{name:'eigenius_load',arguments:{json:JSON.stringify(resources)}}})
});
const rpc=await response.json();
if(!response.ok||rpc.error||rpc.result?.isError)throw Error(JSON.stringify(rpc));
const receipt=JSON.parse(rpc.result.content[0].text);
if(!receipt.success)throw Error(JSON.stringify(receipt));
console.log(JSON.stringify({notebookIri,receipt},null,2));
