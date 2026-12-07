from pathlib import Path

p = Path("static/index.html")
s = p.read_text()

old = '<section id="tournament" class="page"><div class="title"><h2>🏆 Tournament</h2><span>COMING SOON</span></div><div class="card"><h3>Daily Ludo Challenge</h3><p class="muted">অনলাইন ম্যাচ, রুম কোড, matchmaking এবং ফলাফল যাচাইয়ের গেম ইঞ্জিন এখনো সংযুক্ত হয়নি।</p></div></section>'

new = '''<section id="tournament" class="page">
<div class="title"><h2>🏆 Tournament</h2><span id="gameCount">ACTIVE GAMES</span></div>
<div id="customerGameList"><div class="card">গেম লোড হচ্ছে...</div></div>
</section>'''

if old not in s:
    raise SystemExit("Tournament section মেলেনি। কোনো পরিবর্তন করা হয়নি।")

if "async function loadGames()" in s:
    raise SystemExit("loadGames আগে থেকেই আছে।")

if "function go(id,btn){" not in s:
    raise SystemExit("go function পাওয়া যায়নি।")

Path("static/index.html.before_games").write_text(s)

s = s.replace(old, new, 1)

css = '''
.customer-game{background:linear-gradient(145deg,#350057,#210039);border:1px solid #b18a38;border-radius:18px;padding:17px;margin:12px 0;box-shadow:0 8px 22px #0004}
.customer-game h3{color:#ffdc66;font-size:19px;margin:0 0 13px}
.game-info-grid{display:grid;grid-template-columns:1fr 1fr;gap:9px}
.game-info{background:#ffffff0d;border:1px solid #ffffff20;border-radius:11px;padding:11px}
.game-info small{display:block;font-size:11px;color:#d4c4e8}
.game-info b{display:block;font-size:17px;color:#fff;margin-top:4px}
.game-prize{color:#ffe17a!important}
.game-join{width:100%;margin-top:13px}
'''
s = s.replace("</style>", css + "\\n</style>", 1)

js = r'''
function gameSafe(v){
 return String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
async function loadGames(){
 const box=$('customerGameList');
 if(!box)return;
 box.innerHTML='<div class="card">গেম লোড হচ্ছে...</div>';
 try{
  const r=await fetch('/api/games');
  if(!r.ok)throw Error('Game API error: '+r.status);
  const games=await r.json();
  $('gameCount').textContent=games.length+' ACTIVE GAMES';
  if(!games.length){
   box.innerHTML='<div class="card"><h3>🎲 No Active Games</h3><p class="muted">এখন কোনো Active Game নেই। নতুন গেম যোগ হলে এখানে দেখা যাবে।</p></div>';
   return;
  }
  box.innerHTML=games.map(g=>`
   <div class="customer-game">
    <h3>🎲 ${gameSafe(g.name)}</h3>
    <div class="game-info-grid">
     <div class="game-info"><small>Entry Fee / প্রবেশ ফি</small><b>৳${Number(g.join_fee)||0}</b></div>
     <div class="game-info"><small>Winning Price / পুরস্কার</small><b class="game-prize">৳${Number(g.winning_price)||0}</b></div>
     <div class="game-info"><small>App Fee / অ্যাপ ফি</small><b>৳${Number(g.app_fee)||0}</b></div>
     <div class="game-info"><small>Status</small><b style="color:#65e6a5">ACTIVE</b></div>
    </div>
    <button class="btn secondary full game-join" disabled>JOIN NOW — শীঘ্রই চালু হবে</button>
   </div>`).join('');
 }catch(e){
  box.innerHTML='<div class="card">গেম লোড করা যায়নি। আবার চেষ্টা করুন।<br><small>'+gameSafe(e.message)+'</small><button class="btn full" onclick="loadGames()">Refresh Games</button></div>';
 }
}
'''
marker = "async function refresh(){"
if marker not in s:
    raise SystemExit("refresh function পাওয়া যায়নি।")

s = s.replace(marker, js + "\\n" + marker, 1)
s = s.replace("function go(id,btn){", "function go(id,btn){if(id==='tournament')loadGames();", 1)

p.write_text(s)
print("SUCCESS: Customer Tournament Game List connected.")
print("Backup: static/index.html.before_games")
