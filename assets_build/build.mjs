import {build} from 'esbuild';
import {gzipSync} from 'node:zlib';
import {writeFileSync,copyFileSync} from 'node:fs';
const result=await build({entryPoints:['scene.js'],bundle:true,format:'esm',minify:true,write:false,legalComments:'none',target:'es2020'});
writeFileSync('../geocorrelate/visual/bundle.b64',gzipSync(result.outputFiles[0].contents,{level:9}).toString('base64'));
copyFileSync('node_modules/three/LICENSE','../geocorrelate/visual/LICENSE-three.txt');
