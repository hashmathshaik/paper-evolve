import {samePaper} from '../evolve/paper-identity.js';
import {createLatestTask} from '../evolve/ui-task.js';
import {readableText,textHTML,paragraphsHTML} from '../evolve/text-format.js';
import {evolutionHash,parseRoute} from '../evolve/evolution-route.js';
import {repositoryInfo} from '../evolve/contribution-repository.js';
import {routeConnections,CARD} from '../evolve/graph-layout.js';
import {classify,readRecord} from '../evolve/record-model.js';
function equal(actual,expected){if(actual!==expected)throw new Error(`Expected ${JSON.stringify(expected)}, got ${JSON.stringify(actual)}`)}
function check(value,label){if(!value)throw new Error(label)}
equal(readableText('An \\textit{a priori} model with 10\\% gain and 4\\times speedup.'),'An a priori model with 10% gain and 4× speedup.');
equal(readableText('We use $\\textbf{x}_i \\times 2$.'),'We use $\\textbf{x}_i \\times 2$.');
equal(readableText('A \\textbf{nested \\textit{phrase}}.'),'A nested phrase.');
equal(readableText('See \\href{https://example.org/code}{the code}.'),'See the code (https://example.org/code).');
equal(paragraphsHTML('First paragraph.\n\nSecond paragraph.'),'<p>First paragraph.</p><p>Second paragraph.</p>');
const evil=textHTML('<img src=x onerror=alert(1)> \\href{javascript:alert(1)}{click}');
check(!evil.includes('<img'),'Raw source HTML must not become executable');
check(!evil.includes('href="javascript:'),'Source links must remain HTTP(S) only');
const linked=textHTML('Code: https://example.org/repo.');
check(linked.includes('href="https://example.org/repo"'),'Trailing punctuation is not part of a link');
check(linked.endsWith('</a>.'),'Keep punctuation visible');
const math=globalThis.katex.renderToString('x^2 + y^2', {throwOnError:false,trust:false});
check(math.includes('class="katex"'),'Bundled math renderer works');
const unsafe=globalThis.katex.renderToString('\\href{javascript:alert(1)}{click}',{throwOnError:false,trust:false});
check(!/<a\s/.test(unsafe),'Math must not create untrusted links');


const known={title:'CacheGen: KV Cache Compression',source_url:'https://arxiv.org/abs/2310.07240'};
check(samePaper({t:'Same paper, another version',u:'https://arxiv.org/pdf/2310.07240v2.pdf'},known),'ArXiv versions preserve paper identity');
check(!samePaper({t:'CacheGen: A different paper',u:'https://example.org/other'},known),'A title prefix must not select an unrelated example');
check(!samePaper({t:known.title,u:'https://example.org/different'},known),'Different explicit source URLs override coincidentally equal titles');
check(samePaper({t:'  CACHEGEN:  KV Cache Compression '},known),'A title-only record may match the complete normalized title');
check(!samePaper({u:'https://openreview.net/forum?id=one'},{source_url:'https://openreview.net/forum?id=two'}),'OpenReview paper IDs cannot be discarded');
const gate=createLatestTask(),painted=[];
function pending(){let resolve;const promise=new Promise(done=>{resolve=done});return {promise,resolve}}
function request(promise){const task=gate.begin();return promise.then(value=>{if(task.isCurrent())painted.push(value)})}
const first=pending(),second=pending(),firstWork=request(first.promise),secondWork=request(second.promise);
second.resolve('second paper');await secondWork;first.resolve('first paper');await firstWork;
equal(JSON.stringify(painted),JSON.stringify(['second paper']));
const leaving=pending(),leavingWork=request(leaving.promise);gate.cancel();leaving.resolve('paper after leaving the view');await leavingWork;
equal(JSON.stringify(painted),JSON.stringify(['second paper']));
print('Frontend text and math checks passed.');

const chosenPaper={u:'https://openreview.net/forum?id=paper&note=version'};
equal(parseRoute(evolutionHash(chosenPaper)).paper,chosenPaper.u);
equal(parseRoute(evolutionHash({source_url:chosenPaper.u})).paper,chosenPaper.u);
equal(parseRoute('#evolution').paper,null);
equal(parseRoute('').view,'evolution');
equal(parseRoute('#landscape').view,'map');
equal(parseRoute('#browse').view,'browse');
equal(parseRoute('#evolution?paper=javascript%3Aalert(1)').paper,null);
equal(parseRoute('#evolution?paper=%E0%A4%A').paper,null);
print('Evolution routes preserve paper identity across reload and history.');
equal(repositoryInfo({},'http://localhost:8765/contribute.html'),null);
equal(repositoryInfo({},'https://researcher.github.io/paper-evolve/contribute.html').url,'https://github.com/researcher/paper-evolve');
equal(repositoryInfo({},'https://researcher.github.io/contribute.html').repository,'researcher/researcher.github.io');
equal(repositoryInfo({repository:'team/research-graph'},'https://example.org/contribute.html').forkURL,'https://github.com/team/research-graph/fork');
equal(repositoryInfo({repository:'https://untrusted.example/key'},'http://localhost/'),null);
equal(repositoryInfo({},'https://researcher.github.io/%2e%2e/contribute.html'),null);
equal(repositoryInfo(null,'http://localhost/'),null);
print('Contribution repository links respect explicit identity and Pages project paths.');

// One focus paper fanning out to six later papers: the layout that used to stack every line on one corridor.
const at=(col,lane)=>({x:24+col*320,y:86+lane*278}),focus=at(1,0),later=[at(2,0),at(2,1),at(3,0),at(3,1),at(4,0),at(5,0)];
const cards=[at(0,0),focus,at(1,1),at(2,2),...later],routes=routeConnections(later.map(b=>({a:focus,b,text:'Transfers'})),cards,{width:1960,height:944});
const corners=d=>[...d.matchAll(/(-?[\d.]+),(-?[\d.]+)/g)].map(m=>({x:+m[1],y:+m[2]}));
const runs=new Map();
routes.forEach((route,i)=>{
 const points=corners(route.d),b=later[i];
 equal(points[0].x,focus.x+CARD.width);equal(points[0].y,focus.y+CARD.height/2);
 equal(points.at(-1).x,b.x);equal(points.at(-1).y,b.y+CARD.height/2);
 for(const p of points)check(!cards.some(c=>p.x>c.x&&p.x<c.x+CARD.width&&p.y>c.y&&p.y<c.y+CARD.height),'A connection must route around cards');
 // Horizontal runs longer than one gutter must not share a track with another connection.
 for(let k=1;k<points.length;k++){const p=points[k-1],q=points[k];if(p.y===q.y&&Math.abs(q.x-p.x)>120){for(const [y,x0,x1] of runs.get(p.y)||[])check(Math.min(p.x,q.x)>=x1||Math.max(p.x,q.x)<=x0,'Long runs keep separate tracks');runs.set(p.y,[...(runs.get(p.y)||[]),[p.y,Math.min(p.x,q.x),Math.max(p.x,q.x)]])}}
 routes.slice(0,i).forEach(other=>check(Math.abs(other.label.x-route.label.x)>=60||Math.abs(other.label.y-route.label.y)>=22,'Connection labels must not overlap'));
});
print('Connections route around cards on separate tracks with distinct labels.');

// Record viewer: the same quote rule as the validator, and no trust in links from a dropped file.
const packFile={version:'v',topic:'Topic',tasks:[{id:'edge-1',sha256:'s',a:'pa',b:'pb',state:{paper_a:{title:'Earlier',year:2020,abstract:'An earlier abstract.'},paper_b:{title:'Later',year:2022,abstract:'A later abstract.'},citing_sentence:''},sources:{a:{url:'javascript:alert(1)'},b:{url:'https://example.org/b'}}}]};
const passage=(id,text)=>({id,paper_title:id[0]==='a'?'Earlier':'Later',origin_url:'https://example.org/'+id[0],url:'https://example.org/'+id[0]+'.pdf',page:3,text,document_sha256:'d'});
const submissionFile={pack:'proposal-x',submission:{version:'v',contributor:{name:'N',tool:'T',method:'manual'},decisions:[{task_id:'edge-1',task_sha256:'s',decision:{related:true,basis:'explicit_statement',relations:[{type:'Extends',confidence:.9}],reason:'r',inherited:'i',changed:'c',evidence:[{source:'a_passage_research_1',quote:'a quote split\nover two lines'},{source:'b_citation_research_1',quote:'words that are not there'}]},source_material:{passages:[passage('a_passage_research_1','Here is a quote   split over two lines, in context.'),passage('b_citation_research_1','The later paper says something else.')]}}]}};
equal(classify(packFile),'pack');equal(classify(submissionFile),'submission');equal(classify({pack:packFile,submission:submissionFile.submission,review:{}}),'accepted');equal(classify({hello:1}),null);equal(readRecord([[1,2]]),null);
const alone=readRecord([submissionFile]),joined=readRecord([submissionFile,packFile]);
equal(alone.cards[0].earlier.title,'Earlier');equal(alone.cards[0].earlier.year,'');equal(joined.cards[0].earlier.year,2020);
equal(joined.cards[0].earlier.url,'https://example.org/a');equal(readRecord([packFile]).cards[0].earlier.url,'');equal(joined.cards[0].later.url,'https://example.org/b');
equal(joined.quotes.found,1);equal(joined.quotes.missing,1);
equal(joined.cards[0].evidence[0].url,'https://example.org/a.pdf#page=3');equal(joined.cards[0].evidence[1].where,'Page 3 · where it cites the earlier paper');
equal(readRecord([packFile]).cards[0].decided,false);
print('Record viewer reads packs, submissions and accepted records.');
