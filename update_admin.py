p = "static/admin.html"
s = open(p, encoding="utf-8").read()

old_tabs = '''<div class="tabs"><button onclick="tab('requests')">Deposit / Withdraw</button><button class="btn2" onclick="tab('users')">Players</button><button class="btn2" onclick="loadAll()">Refresh</button></div><section id="requests">'''

new_tabs = '''<div class="tabs">
<button onclick="tab('requests')">Deposit / Withdraw</button>
<button class="btn2" onclick="tab('users')">Players</button>
<button class="btn2" onclick="tab('games')">Games</button>
<button class="btn2" onclick="tab('offers')">Offers</button>
<button class="btn2" onclick="tab('referrals')">Referrals</button>
<button class="btn2" onclick="loadAll()">Refresh</button>
</div>
<section id="games" class="hidden">
<h2>Game Management</h2>
<button onclick="addGame()">+ Create Game</button>
<div id="gamesList"></div>
</section>
<section id="offers" class="hidden">
<h2>Offer Management</h2>
<button onclick="addOffer()">+ Create Offer</button>
<div id="offersList"></div>
</section>
<section id="referrals" class="hidden">
<h2>Referral Report</h2>
<button onclick="loadReferrals()">Refresh Report</button>
<div id="referralInfo">লোড হচ্ছে…</div>
</section>
<section id="requests">'''

assert old_tabs in s, "Admin tabs section not found"
s = s.replace(old_tabs, new_tabs, 1)

s = s.replace("let key='';", "let key=localStorage.getItem('ludowin_admin_key')||'';", 1)
s = s.replace("key=j.admin_key;$('login')", "key=j.admin_key;localStorage.setItem('ludowin_admin_key',key);$('login')", 1)

old_tab = "function tab(which){$('requests').classList.toggle('hidden',which!=='requests');$('users').classList.toggle('hidden',which!=='users')}"
new_tab = """function tab(which){
['requests','users','games','offers','referrals'].forEach(x=>$(x).classList.toggle('hidden',x!==which));
if(which==='games')loadGames();
if(which==='offers')loadOffers();
if(which==='referrals')loadReferrals();
}"""
assert old_tab in s, "Tab function not found"
s = s.replace(old_tab, new_tab, 1)

extra = r"""
async function loadGames(){
try{
let a=await call('/games');
$('gamesList').innerHTML=a.map(g=>`<div class="req">
<b>#${g.id} · ${esc(g.name)}</b><br>
Entry Fee: ৳${g.join_fee} · Winning Price: ৳${g.winning_price} · App Fee: ৳${g.app_fee}<br>
Status: ${g.active?'Active':'Off'}<br>
<button onclick="editGame(${g.id})">Edit</button>
<button class="btn2" onclick="gameStatus(${g.id},${g.active?0:1})">${g.active?'Turn Off':'Turn On'}</button>
<button class="btn2" onclick="deleteGame(${g.id})">Delete</button>
</div>`).join('')||'কোনো Game নেই';
}catch(e){$('gamesList').textContent=e.message}
}
async function addGame(){
let name=prompt('Game name লিখুন:');if(!name)return;
let join_fee=Number(prompt('Entry / Join Fee কত?','50'));
let winning_price=Number(prompt('Winning Price কত?','80'));
let app_fee=Number(prompt('App Fee কত?','20'));
let image=prompt('Game image URL (না থাকলে ফাঁকা রাখুন):')||'';
if([join_fee,winning_price,app_fee].some(x=>!Number.isInteger(x)||x<0)){alert('সঠিক পূর্ণ টাকা লিখুন');return}
try{await call('/games',{method:'POST',body:JSON.stringify({name,image,join_fee,winning_price,app_fee})});await loadGames();alert('Game created')}catch(e){alert(e.message)}
}
async function editGame(id){
try{
let a=await call('/games');let g=a.find(x=>x.id===id);if(!g)return;
let name=prompt('Game name:',g.name);if(name===null)return;
let join_fee=Number(prompt('Entry Fee:',g.join_fee));
let winning_price=Number(prompt('Winning Price:',g.winning_price));
let app_fee=Number(prompt('App Fee:',g.app_fee));
let image=prompt('Image URL:',g.image||'')||'';
if([join_fee,winning_price,app_fee].some(x=>!Number.isInteger(x)||x<0)){alert('সঠিক পূর্ণ টাকা লিখুন');return}
await call('/games/'+id,{method:'PUT',body:JSON.stringify({name,image,join_fee,winning_price,app_fee})});await loadGames();alert('Game updated')
}catch(e){alert(e.message)}
}
async function gameStatus(id,active){
try{await call('/games/'+id+'/status?active='+active,{method:'POST'});await loadGames()}catch(e){alert(e.message)}
}
async function deleteGame(id){
if(!confirm('এই Game মুছে ফেলবেন?'))return;
try{await call('/games/'+id,{method:'DELETE'});await loadGames()}catch(e){alert(e.message)}
}
async function loadOffers(){
try{
let a=await call('/offers');
$('offersList').innerHTML=a.map(o=>`<div class="req">
<b>#${o.id} · ${esc(o.title)}</b><br>${esc(o.description)}<br>
${o.active?'Active':'Off'}<br>
<button onclick="editOffer(${o.id})">Edit</button>
<button class="btn2" onclick="offerStatus(${o.id},${o.active?0:1})">${o.active?'Turn Off':'Turn On'}</button>
<button class="btn2" onclick="deleteOffer(${o.id})">Delete</button>
</div>`).join('')||'কোনো Offer নেই';
}catch(e){$('offersList').textContent=e.message}
}
async function addOffer(){
let title=prompt('Offer title:');if(!title)return;
let description=prompt('Offer description:')||'';
let image=prompt('Image URL:')||'';
let link=prompt('Offer link:')||'';
try{await call('/offers',{method:'POST',body:JSON.stringify({title,description,image,link})});await loadOffers();alert('Offer created')}catch(e){alert(e.message)}
}
async function editOffer(id){
try{
let a=await call('/offers');let o=a.find(x=>x.id===id);if(!o)return;
let title=prompt('Offer title:',o.title);if(title===null)return;
let description=prompt('Description:',o.description||'')||'';
let image=prompt('Image URL:',o.image||'')||'';
let link=prompt('Offer link:',o.link||'')||'';
await call('/offers/'+id,{method:'PUT',body:JSON.stringify({title,description,image,link})});await loadOffers();alert('Offer updated')
}catch(e){alert(e.message)}
}
async function offerStatus(id,active){
try{await call('/offers/'+id+'/status?active='+active,{method:'POST'});await loadOffers()}catch(e){alert(e.message)}
}
async function deleteOffer(id){
if(!confirm('এই Offer মুছে ফেলবেন?'))return;
try{await call('/offers/'+id,{method:'DELETE'});await loadOffers()}catch(e){alert(e.message)}
}
async function loadReferrals(){
try{
let r=await call('/referrals');
$('referralInfo').innerHTML=`মোট Referral: <b>${r.total}</b><br>সফল Referral: <b>${r.successful}</b><br>পরিশোধিত Bonus: <b>৳${r.bonus_paid}</b><br>প্রতি সফল Referral Bonus: ৳15`;
}catch(e){$('referralInfo').textContent=e.message}
}
"""
assert "</script>" in s, "Script closing tag not found"
s = s.replace("</script>", extra + """
if(key){
$('login').classList.add('hidden');
$('panel').classList.remove('hidden');
loadAll().catch(()=>{localStorage.removeItem('ludowin_admin_key');key='';$('panel').classList.add('hidden');$('login').classList.remove('hidden')});
}
</script>""", 1)

open(p, "w", encoding="utf-8").write(s)
print("Admin Panel updated successfully")
