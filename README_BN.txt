LUDOWIN — Customer App + Admin Panel + Backend (Connected MVP)

ডিজাইন: Royal Purple + Gold (#6A0DAD / #FFD700 / #16002B)

যা বাস্তবে কাজ করে:
- ফোন নম্বর ও পাসওয়ার্ড দিয়ে Signup / Login
- SQLite database-এ account ও wallet balance সংরক্ষণ
- Login ছাড়াই নয়, Login-এর পরে Deposit বাধ্যতামূলক না করে সব পেজ দেখা
- bKash / Nagad Deposit request (minimum ৳50), sender number ও Transaction ID
- একই Transaction ID দ্বিতীয়বার জমা দেওয়া বন্ধ
- Withdraw request (minimum ৳200), pending অবস্থায় wallet balance reserve
- Admin Panel: request approve / reject / paid, player list, summary
- Deposit approve হলে wallet-এ টাকা যোগ
- Withdraw reject হলে reserved টাকা ফেরত; Paid করলে request সম্পন্ন
- Customer app-এ request history ও in-app notifications
- Admin URL: /admin | Customer URL: /

পেমেন্ট নম্বর: 01730978082 (bKash/Nagad)
Admin payment verification ম্যানুয়ালি করবেন। Customer টাকা পাঠানোর পর Transaction ID জমা দেবে। Admin নিজের bKash/Nagad অ্যাপে লেনদেন মিলিয়ে তারপর Approve করবেন। Withdraw-এর ক্ষেত্রে Admin আগে নিজে টাকা পাঠিয়ে তারপর Mark as Paid করবেন।

ANDROID / TERMUX-এ চালানো:
1. ZIP Extract করুন। Termux খুলুন।
2. Extract করা LUDOWIN_MVP ফোল্ডারে যান। উদাহরণ:
   cd ~/storage/shared/Download/LUDOWIN_MVP
   (আপনার Extract location আলাদা হলে সেই path ব্যবহার করুন)
3. Python ও প্রয়োজনীয় package ইনস্টল করুন:
   pkg update -y && pkg install python -y
   pip install -r requirements.txt
4. Admin password নিজের মতো শক্তিশালী করে সেট করুন:
   export ADMIN_USER=admin
   export ADMIN_PASSWORD='এখানে_নিজের_গোপন_পাসওয়ার্ড_দিন'
   export DB_PATH=ludowin.db
5. Server চালু করুন:
   uvicorn main:app --host 0.0.0.0 --port 8000
6. Chrome-এ খুলুন:
   Customer App: http://127.0.0.1:8000
   Admin Panel:  http://127.0.0.1:8000/admin
7. Admin Panel-এ Username admin এবং ধাপ 4-এ দেওয়া password দিন।

গুরুত্বপূর্ণ সীমাবদ্ধতা:
- এটি connected MVP/backend starter; production-ready নয়। Public users-এর জন্য চালাতে হলে স্থায়ী HTTPS hosting, secure production database, backup, rate limiting, stronger password/session security এবং security review দরকার। Termux বন্ধ হলে local server-ও বন্ধ হবে।
- APK Forge-এ শুধু index.html দিলে backend তৈরি/হোস্ট হয় না। অনলাইন APK বানাতে হলে আগে এই backend public HTTPS server-এ deploy করে frontend-কে সেই server-এর URL-এ configure করতে হবে, তারপর APK rebuild করতে হবে।
- bKash/Nagad official API, OTP/SMS, phone push notification, actual Ludo game engine, matchmaking, tournament room/result verification এখনো যুক্ত নয়। In-app notifications কাজ করে।
- Tournament screen আপাতত feature placeholder; real-money match চালু নয়। বাংলাদেশে real-money gaming/tournament-এর আইন ও payment provider-এর অনুমোদন যাচাই ছাড়া টাকা নিয়ে tournament চালাবেন না।
- ডিফল্ট admin password ব্যবহার করবেন না। নিজের password সেট না করে ইন্টারনেটে প্রকাশ করবেন না।
