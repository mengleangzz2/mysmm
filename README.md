<p align="center">
  <img src="https://img.shields.io/badge/Telegram-Bot-blue?style=for-the-badge&logo=telegram&logoColor=white"/>
  <img src="https://img.shields.io/badge/Python-3.10+-yellow?style=for-the-badge&logo=python&logoColor=white"/>
  <img src="https://img.shields.io/badge/SMM-smmspeed.top-purple?style=for-the-badge"/>
  <img src="https://img.shields.io/badge/ABA-KHQR-red?style=for-the-badge"/>
  <img src="https://img.shields.io/badge/License-MIT-green?style=for-the-badge"/>
</p>

<h1 align="center">🎯 SMM Speed Panel Bot</h1>

<p align="center">
  <b>Telegram bot សម្រាប់លក់ SMM Services ជាមួយ ABA KHQR Auto-Payment, Admin Panel, និង Tickets System។</b><br/>
  <i>Full-featured Telegram SMM reseller bot with ABA KHQR auto-payment, order management, and ticket system.</i>
</p>

---

## ✨ Features

<table>
<tr>
<td width="50%">

### 👤 User Features
- Account info (Balance, User ID, Total orders)
- Add funds via **ABA KHQR Auto-Pay** (auto polling + deep link)
- Browse services by category
- Place orders (link + quantity)
- Order confirmation with balance check
- Order history with **live status refresh**
- **Status filters:** Pending, Processing, Completed, Partial, Canceled, Failed
- **Tickets:** Speed Up & Cancel requests
- How-to-buy video tutorial

</td>
<td width="50%">

### 🔐 Admin Features
- `/admin` — Full admin dashboard
- **Services:** Add (single/bulk), edit name, edit category, add to category, edit profit %, edit provider ID
- **Orders:** View all, filter by status, search, live check all, cancel + auto-refund
- **Order Stats Dashboard** — count per status
- **Payments:** Add / Remove user balance
- **Broadcast** message to all users
- **Setup** how-to-buy video (file or URL)
- **Settings:** Set API key, set group IDs, locked API URL

</td>
</tr>
</table>

---

## 🏗️ Tech Stack

| Component | Technology |
|-----------|-----------|
| Language | Python 3.10+ |
| Bot Framework | pyTelegramBotAPI (telebot) |
| Payment | ABA PayWay KHQR API |
| SMM Panel | smmspeed.top API v2 |
| Database | SQLite3 (auto-created) |
| QR Code | `qrcode` library |
| Config | python-dotenv |

---

## 📋 Prerequisites

- [x] **Python 3.10+** → [Download](https://www.python.org/downloads/)
- [x] **Telegram Bot Token** from [@BotFather](https://t.me/BotFather)
- [x] **ABA PayWay API Key** from [aba-simple-payway.vercel.app](https://aba-simple-payway.vercel.app/#request-access)
- [x] **SMM API Key** from [smmspeed.top](https://smmspeed.top)
- [x] **3 Telegram Groups** for notifications (deposit / order / ticket)

---

## 🚀 Setup Guide

### Step 1 — Get the files

```
smm-bot/
├── bot.py
├── .env
└── requirements.txt
```

### Step 2 — Install dependencies

```bash
pip install -r requirements.txt
```

Or manually:

```bash
pip install pyTelegramBotAPI requests qrcode[pil] python-dotenv
```

### Step 3 — Configure `.env`

Edit the `.env` file and fill in your values:

```env
BOT_TOKEN=your_bot_token
ADMIN_IDS=your_telegram_id
ABA_API_KEY=your_aba_payway_key
SMM_API_KEY=your_smmspeed_key
DEPOSIT_GROUP_ID=-100xxxxxxxxxx
ORDER_GROUP_ID=-100xxxxxxxxxx
TICKET_GROUP_ID=-100xxxxxxxxxx
```

<details>
<summary><b>📖 .env Variables Reference</b></summary>

| Variable | Required | Description |
|----------|:--------:|-------------|
| `BOT_TOKEN` | ✅ | Telegram bot token from @BotFather |
| `ADMIN_IDS` | ✅ | Your Telegram user ID(s), comma-separated numbers |
| `ABA_API_KEY` | ✅ | ABA PayWay API key for KHQR payment generation |
| `SMM_API_KEY` | ✅ | API key from smmspeed.top |
| `DEPOSIT_GROUP_ID` | ✅ | Group ID for deposit/payment notifications |
| `ORDER_GROUP_ID` | ✅ | Group ID for new order notifications |
| `TICKET_GROUP_ID` | ✅ | Group ID for speed-up / cancel ticket alerts |
| `ABA_BASE_URL` | ❌ | Override ABA PayWay base URL (default: `https://aba-simple-payway.vercel.app/api/aba/payment-gateway/payment`) |

> ⚠️ `SMM_API_URL` is **hardcoded** to `https://smmspeed.top/api/v2` and cannot be changed to any other domain.

</details>

### Step 4 — Create Telegram Groups

Create **3 Telegram groups** and add your bot as **admin** in each:

| Group | Purpose |
|-------|---------|
| 💰 Deposit Group | Notifies when users request/complete deposits |
| 📦 Order Group | Notifies when users place new orders |
| 🎫 Ticket Group | Notifies when users submit speed-up/cancel requests |

To get a group's ID: add [@userinfobot](https://t.me/userinfobot) to the group.

### Step 5 — Run the bot

```bash
python bot.py
```

You should see:
```
INFO SMM Bot starting...
```

---

## 📱 User Commands & Buttons

### Commands

| Command | Description |
|---------|-------------|
| `/start` | Open main menu |

### Main Menu Buttons

| Button | Action |
|--------|--------|
| 👤 Account | View balance, User ID, total orders |
| 💰 Add Funds | Deposit via ABA KHQR (auto-pay + deep link) |
| 🛒 Services | Browse & order SMM services |
| 🎫 Tickets | Submit speed-up or cancel requests |
| 📜 Order History | View orders with status filter & live refresh |
| 📖 How to Buy | Watch admin-configured tutorial video |

### Order Flow

```
🛒 Services
  → Select Category
    → Select Service (shows price/1k)
      → Enter Link / URL
        → Enter Quantity
          → Confirm → ✅ Order Placed
```

### Order History

```
📜 Order History
  ├── 📋 All My Orders
  ├── 🔄 Refresh Status     ← live check from provider
  ├── ⏳ Pending             ← filter by status
  ├── 🔄 In Progress
  ├── ✅ Completed
  ├── ⚠️ Partial
  ├── ❌ Canceled
  ├── 💥 Failed
  └── 🔍 Search Order
```

### Ticket Rules

- Max **5 tickets per 24 hours** per user
- Cannot resubmit a ticket for the **same order** within 24h
- Can only ticket **your own** orders
- Ticket types: ⚡ Speed Up | 🚫 Cancel

---

## 🔐 Admin Panel

Access with `/admin` (admin IDs only).

### Services Management

```
🛒 Services Mgmt
  ├── ➕ Add Service         ← single or bulk IDs (auto-fetch from panel)
  ├── 📂➕ Add to Category   ← select category → enter IDs (auto-fetch new)
  ├── ✏️ Edit Service Name   ← browse categories → select service → rename
  ├── 📂 Edit Category       ← browse categories → rename entire category
  ├── 💹 Edit Service Profit
  ├── 🔄 Edit Provider ID
  └── 📋 List Services
```

| Action | Description |
|--------|-------------|
| ➕ Add Service | Enter single ID → detailed flow, or multiple IDs `1234, 5678` → bulk add with one profit % |
| 📂➕ Add to Category | Select category → enter IDs → existing services moved, new IDs auto-fetched from panel |
| ✏️ Edit Service Name | Browse categories → select service → enter new display name |
| 📂 Edit Category | Browse categories → select → rename (all services in category updated) |
| 💹 Edit Service Profit | Enter provider ID → change profit margin % |
| 🔄 Edit Provider ID | Enter old ID → set new provider service ID |
| 📋 List Services | View all services grouped by category |

### Orders Management

```
📦 Orders Mgmt (opens with stats dashboard)
  ├── 📋 All Orders           ← last 50 with full details
  ├── 🔄 Check All Status     ← bulk live check from provider
  ├── ⏳ Pending Orders        ← filter by status
  ├── 🔄 Processing Orders
  ├── ✅ Completed Orders
  ├── ⚠️ Partial Orders
  ├── ❌ Canceled Orders
  ├── 💥 Failed Orders
  ├── 🔍 Search Order         ← by ID, user ID (u:12345), or link
  └── 🚫 Cancel User Order    ← cancel on provider + auto-refund
```

**Order Statuses:**

| Status | Emoji | Meaning |
|--------|-------|---------|
| Pending | ⏳ | Waiting to start |
| Processing | 🔄 | Being processed |
| In Progress | 🔄 | Being processed |
| Completed | ✅ | Done |
| Partial | ⚠️ | Partially completed |
| Canceled | ❌ | Cancelled |
| Failed | 💥 | Failed to process |

### Payment Management

| Action | Description |
|--------|-------------|
| ➕ Add Funds | Add balance to any user by ID |
| ➖ Remove Funds | Remove balance from any user by ID |

### Other Admin Features

| Feature | Description |
|---------|-------------|
| 📢 Broadcast | Send a message to all registered users |
| 🎬 Setup Video | Upload video file or paste URL for "How to Buy" |
| 🔑 Set API Key | Update SMM panel API key |
| 🌐 Set API URL | Only `https://smmspeed.top/api/v2` accepted |
| 💬 Set Deposit Group | Set deposit notification group ID |
| 📦 Set Order Group | Set order notification group ID |
| 🎫 Set Ticket Group | Set ticket notification group ID |

---

## 📁 Project Structure

```
smm-bot/
├── bot.py              # Main bot (all-in-one)
├── .env                # Your configuration (keep private!)
├── requirements.txt    # Python dependencies
├── smm_bot.db          # SQLite database (auto-created on first run)
└── README.md           # This file
```

### Database Tables

| Table | Purpose |
|-------|---------|
| `users` | User IDs, balances, registration date |
| `orders` | All orders with status, charge, provider OID |
| `services` | Services: provider ID, name, category, rate, profit % |
| `deposits` | Deposit history and transaction IDs |
| `tickets` | Speed-up and cancel ticket records |
| `settings` | Bot settings (API key, URL, video, group IDs) |

---

## 💰 Pricing Logic

User price is calculated as:

```
user_price = provider_rate × (1 + profit% / 100)
```

Example: Provider rate `$0.50/1k` + `20% profit` → User pays `$0.60/1k`

---

## 💳 Payment Flow (ABA KHQR)

```
User taps 💰 Add Funds
  → Enter amount (min $1.00)
    → Bot creates payment via ABA PayWay API
      → QR code image sent to user
      → "📱 Open ABA App" deep link button (mobile)
        → Bot auto-polls payment status every 10s for 5 minutes
          → ✅ Payment confirmed → balance added
          → ⏰ Timeout → user contacted with transaction ID
```

**ABA PayWay API Endpoints used:**
- `POST /create-payment` — Generate KHQR code + deep link
- `POST /check-payment/transaction_id` — Check payment status
- `POST /check-payment/md5` — Fallback status check

---

## 🔒 Security Notes

- Admin access restricted to `ADMIN_IDS` only
- SMM API URL is **hardcoded** — cannot be pointed to other domains
- User input is HTML-escaped to prevent injection
- Ticket system prevents abuse (5/day limit, ownership check)
- KHQR payment verified server-side via polling
- Order cancellation refunds the **user-charged amount** (not cost price)

---

## 🔄 Background Tasks

The bot runs a background thread every **60 seconds** to:
- Sync order statuses from SMM provider (all 7 statuses)
- Auto-detect provider-cancelled or failed orders
- Auto-refund users when provider cancels or fails an order
- Notify users on completion, partial, cancellation, or failure

---

## 🤝 Contributing

1. Fork the repository
2. Create your feature branch: `git checkout -b feature/new-feature`
3. Commit: `git commit -m 'Add feature'`
4. Push: `git push origin feature/new-feature`
5. Open a Pull Request

---

## 📄 License

MIT License — see [LICENSE](LICENSE) for details.

---

<p align="center">Made with ❤️ for the Cambodian SMM community</p>