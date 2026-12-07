from pathlib import Path
p = Path("static/index.html")
s = p.read_text()

old_profile = '''<section id="profile" class="page"><div class="title"><h2>👤 My Profile</h2></div><div class="card"><div class="rowitem">নাম: <b id="profileName">—</b></div><div class="rowitem">মোবাইল: <b id="profilePhone">—</b></div><div class="rowitem">Account: <b>Active</b></div></div><div class="title"><h2>Support & Guidelines</h2></div><div class="card"><div class="rowitem">WhatsApp Support: <b>01730978082</b></div><div class="rowitem">Deposit ও Withdraw অ্যাডমিন যাচাই করবেন।</div><div class="rowitem">ভুল Transaction ID বা প্রতারণামূলক তথ্য দিলে অ্যাকাউন্ট সীমিত হতে পারে।</div></div><button class="btn secondary full" onclick="logout()">LOG OUT</button></section>'''

new_profile = '''<section id="profile" class="page">
<div class="title"><h2>👤 My Profile</h2><span>LUDOWIN</span></div>
<div class="card"><div class="rowitem">নাম / Name: <b id="profileName">—</b></div><div class="rowitem">মোবাইল / Mobile: <b id="profilePhone">—</b></div><div class="rowitem">Account: <b>Active</b></div></div>
<div class="title"><h2>⚙️ Account & Support</h2><span>PREMIUM MENU</span></div>
<div class="profile-menu">
<button class="profile-option" onclick="go('wallet')"><span class="option-icon gold">৳</span><span><b>Deposit / টাকা জমা</b><small>bKash ও Nagad দিয়ে টাকা জমা দিন</small></span><i>›</i></button>
<button class="profile-option" onclick="go('wallet');setTimeout(()=>showMoney('withdraw'),100)"><span class="option-icon green">↗</span><span><b>Withdraw / টাকা উত্তোলন</b><small>উত্তোলনের আবেদন করুন</small></span><i>›</i></button>
<button class="profile-option" onclick="openInfo('privacy')"><span class="option-icon purple">🔒</span><span><b>Privacy Policy / গোপনীয়তা নীতি</b><small>সম্পূর্ণ নীতিমালা ও ব্যবহারের নিয়ম</small></span><i>›</i></button>
<a class="profile-option" href="https://wa.me/8801730978082" target="_blank" rel="noopener"><span class="option-icon whatsapp">☎</span><span><b>Live Chat / WhatsApp</b><small>01730978082 · সরাসরি যোগাযোগ</small></span><i>›</i></a>
<div class="profile-option inactive"><span class="option-icon facebook">f</span><span><b>Facebook Page</b><small>লিংক শীঘ্রই যুক্ত হবে</small></span><i>›</i></div>
<div class="profile-option inactive"><span class="option-icon telegram">➤</span><span><b>Telegram Group</b><small>লিংক শীঘ্রই যুক্ত হবে</small></span><i>›</i></div>
<button class="profile-option" onclick="openInfo('language')"><span class="option-icon blue">文</span><span><b>Language / ভাষা</b><small>বাংলা অথবা English নির্বাচন করুন</small></span><i>›</i></button>
<button class="profile-option" onclick="openInfo('about')"><span class="option-icon purple">ⓘ</span><span><b>About / পরিচিতি</b><small>LUDOWIN সম্পর্কে জানুন</small></span><i>›</i></button>
</div>
<button class="btn secondary full" onclick="logout()">↪ LOG OUT / লগ আউট</button>
<div id="infoModal" class="info-modal hide"><div class="info-panel"><div class="info-head"><b id="infoTitle">LUDOWIN</b><button onclick="closeInfo()">✕</button></div><div id="infoContent" class="info-content"></div><button class="btn full" onclick="closeInfo()">CLOSE / বন্ধ করুন</button></div></div>
</section>'''

if old_profile not in s:
    raise SystemExit("পুরোনো Profile অংশ মেলেনি। কোনো পরিবর্তন করা হয়নি।")
if 'id="infoModal"' in s:
    raise SystemExit("নতুন Profile menu আগে থেকেই আছে। আবার পরিবর্তন করা হয়নি।")

Path("static/index.html.profile_backup").write_text(s)
s = s.replace(old_profile, new_profile, 1)

old_pay = '<div id="payInfo" class="notice">Send Money নম্বর: <b>01730978082</b><br>শুধু bKash/Nagad-এ Send Money করে Transaction ID দিন।</div>'
new_pay = '''<div id="payInfo" class="notice">
<b>নিচের আপনার পছন্দের মাধ্যমটি নির্বাচন করে Send Money করুন</b>
<div class="pay-brand-list">
<div class="pay-brand"><span class="pay-logo bkash-logo">bK</span><span><b>bKash Personal</b><strong>01730978082</strong><small>Send Money করুন</small></span></div>
<div class="pay-brand"><span class="pay-logo nagad-logo">N</span><span><b>Nagad Personal</b><strong>01730978082</strong><small>Send Money করুন</small></span></div>
</div>
<small>টাকা পাঠানোর পর সঠিক Transaction ID লিখে Deposit Request Submit করুন। অ্যাডমিন যাচাই করে অনুমোদন করবেন।</small>
</div>'''
if old_pay not in s:
    raise SystemExit("Deposit payment info মেলেনি। Profile পরিবর্তন হয়েছে, payment info পরিবর্তন হয়নি।")
s = s.replace(old_pay, new_pay, 1)

css = '''
.profile-menu{display:grid;gap:10px;margin:12px 0}
.profile-option{width:100%;display:flex;align-items:center;gap:12px;text-align:left;text-decoration:none;color:#fff;background:linear-gradient(120deg,#351052,#220039);border:1px solid #70418b;border-radius:15px;padding:13px;min-height:68px}
.profile-option>span:nth-child(2){flex:1;min-width:0}
.profile-option b{display:block;font-size:14px}
.profile-option small{display:block;font-size:11px;margin-top:4px;color:#d4c4e8}
.profile-option i{font-size:24px;color:#ffd700;font-style:normal}
.option-icon{width:42px;height:42px;flex:0 0 42px;border-radius:13px;display:grid;place-items:center;font-size:23px;font-weight:900}
.option-icon.gold{background:#674600;color:#ffe17a}.option-icon.green{background:#075c42;color:#65ffc2}
.option-icon.purple{background:#512078;color:#e4bdff}.option-icon.whatsapp{background:#087b42;color:#fff}
.option-icon.facebook{background:#1877f2;color:#fff;font-family:Arial;font-size:28px}
.option-icon.telegram{background:#168ac4;color:#fff}.option-icon.blue{background:#174b82;color:#fff}
.profile-option.inactive{opacity:.8;cursor:default}
.info-modal{position:fixed;inset:0;background:#090012eF;z-index:50;display:flex;align-items:center;justify-content:center;padding:14px}
.info-panel{width:min(520px,100%);max-height:88vh;overflow:auto;background:linear-gradient(145deg,#310052,#180027);border:1px solid #d4a72c;border-radius:19px;padding:16px;box-shadow:0 15px 50px #000b}
.info-head{display:flex;justify-content:space-between;align-items:center;color:#ffd700;font-size:18px;margin-bottom:12px}
.info-head button{background:#492064;color:white;border:1px solid #8c5cab;border-radius:9px;padding:7px 12px}
.info-content{font-size:13px;line-height:1.75;color:#f5eaff}
.info-content h3{color:#ffd700;font-size:15px;margin:15px 0 5px}
.info-content p,.info-content li{margin:5px 0}
.pay-brand-list{display:grid;gap:9px;margin:12px 0}
.pay-brand{display:flex;align-items:center;gap:12px;background:#1b092b;border:1px solid #80609c;border-radius:12px;padding:10px}
.pay-brand>span:last-child{display:grid;gap:2px}
.pay-logo{width:43px;height:43px;border-radius:12px;display:grid;place-items:center;color:white;font-weight:900;font-size:19px}
.bkash-logo{background:#d81b60}.nagad-logo{background:#e53935}
.pay-brand strong{font-size:17px;color:#ffe17a;letter-spacing:1px}
.pay-brand small{font-size:11px;color:#d4c4e8}
'''
s = s.replace('</style>', css + '\\n</style>', 1)

js = r'''
let lwLanguage=localStorage.getItem('lwLanguage')||'bn';
function closeInfo(){if($('infoModal'))$('infoModal').classList.add('hide')}
function openInfo(which){
 const title=$('infoTitle'), content=$('infoContent');
 const bn=lwLanguage==='bn';
 if(which==='privacy'){
 title.textContent=bn?'গোপনীয়তা নীতি ও সম্পূর্ণ নির্দেশিকা':'Privacy Policy & Complete Guide';
 content.innerHTML=bn?`
 <h3>১. LUDOWIN কীভাবে ব্যবহার করবেন</h3><ol><li>মোবাইল নম্বর ও পাসওয়ার্ড দিয়ে Signup করুন বা Login করুন।</li><li>অ্যাপের Home, Tournament, Wallet, History ও Profile ঘুরে দেখুন।</li><li>ম্যাচে অংশ নেওয়ার আগে Entry Fee, পুরস্কার ও ম্যাচের শর্ত ভালোভাবে পড়ুন।</li><li>একটি ব্যক্তিগত অ্যাকাউন্ট ব্যবহার করুন এবং নিজের লগইন তথ্য গোপন রাখুন।</li></ol>
 <h3>২. Deposit করার নিয়ম</h3><ol><li>Wallet থেকে Deposit নির্বাচন করুন।</li><li>bKash Personal অথবা Nagad Personal বেছে নিন।</li><li>নির্বাচিত নম্বরে Send Money করুন: <b>01730978082</b>।</li><li>টাকার পরিমাণ, নিজের পাঠানো নম্বর এবং Transaction ID লিখুন।</li><li>Request Submit করুন। অ্যাডমিন যাচাই করে অনুমোদন করলে ব্যালেন্স আপডেট হবে।</li></ol><p><b>ন্যূনতম Deposit: ৳৫০।</b> ভুল নম্বরে টাকা পাঠানোর আগে নম্বর যাচাই করুন।</p>
 <h3>৩. Withdraw করার নিয়ম</h3><ol><li>Wallet থেকে Withdraw নির্বাচন করুন।</li><li>টাকার পরিমাণ ও যে নম্বরে টাকা নিতে চান সেটি লিখুন।</li><li>Withdraw Request Submit করুন।</li><li>অ্যাডমিন যাচাই করে পেমেন্ট সম্পন্ন করবেন; অ্যাপের History/Notification-এ অবস্থা দেখুন।</li></ol><p><b>ন্যূনতম Withdraw: ৳২০০।</b> Deposit-এর টাকা, Welcome Bonus, Referral Bonus বা অন্য Bonus উত্তোলনযোগ্য নয়। শুধুমাত্র ম্যাচে বৈধভাবে অর্জিত জেতার টাকা উত্তোলনযোগ্য।</p>
 <h3>৪. কোন কারণে Account Ban বা Suspend হতে পারে</h3><ul><li>একাধিক বা ভুয়া অ্যাকাউন্ট তৈরি করা।</li><li>ভুল Transaction ID, ভুয়া পেমেন্ট প্রমাণ বা প্রতারণার চেষ্টা।</li><li>গেমে Cheat, Hack, Bot বা অননুমোদিত সফটওয়্যার ব্যবহার।</li><li>অন্য খেলোয়াড়ের সঙ্গে ফলাফল সাজানো বা ম্যাচে কারচুপি।</li><li>অন্যের অ্যাকাউন্ট ব্যবহার, হুমকি, হয়রানি বা অশালীন আচরণ।</li><li>অ্যাপের নিরাপত্তা নষ্ট করার চেষ্টা বা নিয়ম ভঙ্গ।</li></ul><p>অভিযোগ বা সন্দেহ থাকলে যাচাই চলাকালে অ্যাকাউন্ট সাময়িকভাবে সীমিত হতে পারে। ভুল সিদ্ধান্ত মনে হলে Support-এ যোগাযোগ করুন।</p>
 <h3>৫. Fair Play ও ম্যাচের নিয়ম</h3><ul><li>ম্যাচে যোগ দেওয়ার আগে Entry Fee ও পুরস্কার নিশ্চিত করুন।</li><li>নিজের পালা অনুযায়ী খেলুন; ইচ্ছাকৃতভাবে ম্যাচ নষ্ট করবেন না।</li><li>প্রতিপক্ষকে সম্মান করুন এবং ফলাফল নিয়ে বিরোধ হলে প্রমাণসহ রিপোর্ট করুন।</li><li>প্রযুক্তিগত সমস্যা হলে Support-এ জানান; যাচাই ছাড়া জয়ের দাবি গ্রহণ করা হবে না।</li></ul>
 <h3>৬. Privacy / ব্যক্তিগত তথ্য</h3><p>অ্যাকাউন্ট পরিচালনা, পেমেন্ট যাচাই, নিরাপত্তা, নোটিফিকেশন ও Support দেওয়ার জন্য প্রয়োজনীয় তথ্য ব্যবহার করা হয়। পাসওয়ার্ড কারও সঙ্গে শেয়ার করবেন না। নিরাপত্তা ও আইনগত প্রয়োজন ছাড়া ব্যক্তিগত তথ্যের অপব্যবহার করা যাবে না।</p>
 <h3>৭. Refund, Referral ও Bonus</h3><p>ভুল পেমেন্ট, ডুপ্লিকেট লেনদেন বা বাতিল ম্যাচের অভিযোগ প্রমাণসহ Support-এ জানান। Refund বা Referral Bonus প্রযোজ্য হলে অ্যাডমিন যাচাই করে সিদ্ধান্ত দেবেন। Bonus-এর শর্ত অফার অনুযায়ী প্রযোজ্য হবে।</p>
 <h3>৮. Support ও Dispute</h3><p>সহায়তার জন্য WhatsApp Live Chat: <b>01730978082</b>। পেমেন্টের Transaction ID, পরিমাণ ও সমস্যার বিবরণ দিন। যাচাইয়ের জন্য সময় লাগতে পারে।</p>
 <p><b>গুরুত্বপূর্ণ:</b> অর্থ লেনদেন বা Paid Match ব্যবহারের আগে আপনার এলাকার আইন ও বয়সসংক্রান্ত বিধিনিষেধ মেনে চলুন।</p>`:`
 <h3>1. How to use LUDOWIN</h3><ol><li>Sign up or log in using your mobile number and password.</li><li>Explore Home, Tournament, Wallet, History and Profile.</li><li>Read the entry fee, prize and match conditions before joining.</li><li>Use one genuine account and keep your login details private.</li></ol>
 <h3>2. How to Deposit</h3><ol><li>Open Wallet and choose Deposit.</li><li>Select bKash Personal or Nagad Personal.</li><li>Send Money to <b>01730978082</b>.</li><li>Enter amount, sender number and Transaction ID.</li><li>Submit the request. Admin will verify and approve it.</li></ol><p><b>Minimum Deposit: ৳50.</b> Verify the number before sending money.</p>
 <h3>3. How to Withdraw</h3><ol><li>Choose Withdraw in Wallet.</li><li>Enter amount and receiving number.</li><li>Submit your withdrawal request.</li><li>Admin will verify and process payment. Check History/Notifications for status.</li></ol><p><b>Minimum Withdraw: ৳200.</b> Deposits, Welcome Bonuses, Referral Bonuses and other bonus funds are not withdrawable. Only valid match winnings can be withdrawn.</p>
 <h3>4. Reasons for Account Ban or Suspension</h3><ul><li>Creating multiple or fake accounts.</li><li>Submitting false Transaction IDs or fake payment proof.</li><li>Cheating, hacking, bots or unauthorized software.</li><li>Match fixing or manipulating results.</li><li>Using another person's account, threats, harassment or abusive conduct.</li><li>Attempting to compromise app security or repeatedly breaking rules.</li></ul><p>An account may be temporarily restricted while a complaint is investigated. Contact Support if you believe a decision is incorrect.</p>
 <h3>5. Fair Play and Match Rules</h3><ul><li>Confirm entry fee and prize before joining.</li><li>Play fairly and do not intentionally disrupt a match.</li><li>Respect other players and report disputes with evidence.</li><li>Technical issues and winner claims are subject to verification.</li></ul>
 <h3>6. Privacy</h3><p>Necessary information may be used for account operation, payment verification, security, notifications and support. Never share your password.</p>
 <h3>7. Refunds, Referrals and Bonuses</h3><p>Report incorrect payments, duplicate transactions or cancelled-match issues to Support with evidence. Admin will review applicable refunds and referral rewards under the relevant offer terms.</p>
 <h3>8. Support and Disputes</h3><p>WhatsApp Live Chat: <b>01730978082</b>. Provide your Transaction ID, amount and issue details. Verification may take time.</p>
 <p><b>Important:</b> Follow applicable local laws and age restrictions before using paid matches or money services.</p>`;
 }else if(which==='language'){
 title.textContent=bn?'ভাষা নির্বাচন করুন':'Choose Language';
 content.innerHTML='<p>অ্যাপের ভাষা নির্বাচন করুন / Select your preferred language.</p><button class="btn full" onclick="changeLanguage(\\'bn\\')">বাংলা (Bangla)</button><button class="btn secondary full" onclick="changeLanguage(\\'en\\')">English</button>';
 }else{
 title.textContent=bn?'LUDOWIN সম্পর্কে':'About LUDOWIN';
 content.innerHTML=bn?'<h3>🎲 LUDOWIN</h3><p>LUDOWIN একটি Ludo Tournament অ্যাপ। এখানে অ্যাকাউন্ট, টুর্নামেন্ট, Wallet, Deposit, Withdraw Request, History ও Support সুবিধা রয়েছে।</p><p>ম্যাচের ফলাফল ও পেমেন্ট অ্যাডমিন যাচাইয়ের অধীন।</p>':'<h3>🎲 LUDOWIN</h3><p>LUDOWIN is a Ludo Tournament app with account, tournament, wallet, deposit, withdrawal request, history and support features.</p><p>Match results and payments are subject to admin verification.</p>';
 }
 $('infoModal').classList.remove('hide');
}
function changeLanguage(lang){lwLanguage=lang;localStorage.setItem('lwLanguage',lang);closeInfo();alert(lang==='bn'?'বাংলা ভাষা নির্বাচন করা হয়েছে।':'English language selected.');}
'''
if 'function openInfo(which)' not in s:
    marker = 'async function refresh(){'
    if marker not in s:
        raise SystemExit("JavaScript refresh function পাওয়া যায়নি।")
    s = s.replace(marker, js + '\\n' + marker, 1)

p.write_text(s)
print("SUCCESS: Profile menu, Privacy Policy, bilingual policy, About, Language, WhatsApp Live Chat and payment logos added.")
print("Backup: static/index.html.profile_backup")
