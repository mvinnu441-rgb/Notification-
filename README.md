# LZT Seller Notifier Bot

## 1. Telegram side
1. @BotFather -> /newbot -> BOT_TOKEN copy karo.
2. @userinfobot se apna user id lo -> ADMIN_IDS.
3. Group banao -> Group settings -> **Topics ON** karo.
4. Bot ko group me add karo aur **admin** bana do (Manage Topics / send messages).
5. Har category ke liye ek Topic banao (e.g. "Telegram", "TikTok").

## 2. LZT access
**Free mode (default, `LZT_MODE=web`)**: koi subscription/token nahi chahiye. Bot public seller page padhta hai.
Agar site block kare (403/"Just a moment"): browser me lzt.market kholo -> F12 -> Network -> kisi request ke Headers se `Cookie` copy karo -> `.env` me `LZT_COOKIE=...`.

**API mode (`LZT_MODE=api`, optional)**:
1. lolz.live -> Account -> API Access.
2. **Important:** "Access to the Market API" abhi "No" hai. Market API ke liye
   200 sympathies chahiye YA monthly subscription ("Purchase" button) lena padega.
3. Access milne par "Add New Client" -> naya client banao -> "Get a token".
   Scopes: **read** aur **market** select karo.
4. Token ko LZT_TOKEN me daalo.

## 3. Run (VPS)
    pip install -r requirements.txt
    cp .env.example .env     # aur values bharo
    python bot.py

Background me chalane ke liye:  `screen -S lzt` -> `python bot.py` -> Ctrl+A, D
(ya `nohup python bot.py &`)

## 4. Use
Topic ke andar bhejo:
- `/add 8897365` ya `/add https://lzt.market/user/8897365/items`
- `/remove 8897365`
- `/list`

Naya item aate hi usi topic me title, price aur link aa jayega.
Add karte time jo items already listed hain wo ignore hote hain.

## Troubleshooting
- "LZT API 403/401" -> token ya Market API access/subscription ya scope galat.
- 429 / rate limit -> CHECK_EVERY badhao (60).
- Notification nahi aa raha -> bot admin hai? topic me /add kiya?
