# Pearl — Product Map

> **What this file is:** the single place that explains WHAT Pearl does, for WHO, and on WHICH screen.
> Read it before changing any screen. Update it after every feature.
> Its main use: the big UI/UX pass, so every screen is easy for a shop owner who is not technical.

Last updated: 23 December 2026 (after Slice 1 — Menu)

---

## 1. Pearl in one sentence

Pearl is an AI shop assistant for small businesses in Malaysia (start: Kuala Lumpur). It **answers** customers 24/7
in English, Bahasa Melayu, 中文 and தமிழ், using only the shop's own information, and it **does things**:
takes orders and bookings. Later it will also **speak** (voice), work on **WhatsApp**, and answer **phone calls**.

Pearl is like a shop worker:

| Part | What it means | Status |
|---|---|---|
| 🧠 Brain | Knows the shop (reads its PDFs) | ✅ Built |
| 📋 Menu | Knows what the shop sells and the exact prices | ✅ Built |
| 🖐️ Hands | Takes orders and bookings | ⏳ Next (Slices 2–3) |
| 👂👄 Ears + mouth | Listens and speaks (voice) | ⏳ Planned — a REAL feature, never "coming soon" |
| 📱 Phone | WhatsApp, then real phone calls | ⏳ Planned |

---

## 2. The people who use Pearl

| Person | Who they are | What they want | How they get in |
|---|---|---|---|
| **Shop owner** | Runs a café, bakery, restaurant, salon in KL. Busy, often on a phone, not technical. | Fewer repeated questions, more orders, no mistakes | Their **owner key** (shown once at sign-up) |
| **Customer** | The shop's customers | Quick answers, order or book without waiting | No login. Just the shop's **chat link** |
| **Platform admin (Ahmed)** | Runs Pearl | Create/activate shops, read demo requests | The **master key** (`ADMIN_KEY` in `.env`) |

> UX rule: write every screen for the **shop owner**, in simple words. Never show technical words
> (slug, API, chunk, embedding, 402...) on the screen.

---

## 3. Screens that exist today

| Address | Who | What it does |
|---|---|---|
| `/` | Everyone | Homepage: what Pearl is, 3 steps, buttons **Start free trial**, **See a live demo**, **Book a demo**, **Owner login** |
| `/start` | New owner | Form: shop name, chat link (fills itself from the name), email → creates a **free trial** shop → shows the **owner key ONCE** (Copy button + "I saved my key" checkbox) → dashboard |
| `/login` | Owner | Chat link (or the full link pasted) + owner key → dashboard |
| `/admin/{shop}` | Owner | Dashboard: trial bar, checklist, tabs **📄 Documents** and **🍽️ Menu** |
| `/chat/{shop}` | Customer | Chat with the shop's Pearl. Shows "Free trial · N answers left" for trial shops, and a "trial finished → Book a demo" card at the end |
| `/demo` | Owner / visitor | "Book a demo" form (name, email, WhatsApp, message). Knows which shop sent it (`?shop=`) |
| `/admin`, `/chat` | — | Shortcuts: `/admin` → `/login`, `/chat` → the Sunrise Bakery demo |
| `/docs` (backend) | Ahmed | The API's test page (Swagger). Read demo requests here with the master key |

### Dashboard today (`/admin/{shop}`)

- **Trial bar** (trial shops only): "3 of 3 free answers left · upload up to 3 times · Get unlimited →"
- **Checklist:** ① Upload your menu or FAQ ✓ ② Test your Pearl ③ Share your chat link (Copy) ✓
- **📄 Documents tab:** drop a PDF → Pearl learns it → list "What Pearl knows"
- **🍽️ Menu tab:**
  - ✨ **Read menu from my PDFs** → Pearl suggests items as **Drafts** (customers can't see drafts)
  - Edit name / price by clicking (saved when you leave the box)
  - **Available / Sold out** checkbox (sold out = hidden from customers)
  - **Add item** by hand (live right away)
  - **Publish N items** → drafts go live
- **Lock** button (forgets the key in this browser tab)

---

## 4. Features and their rules

### 4.1 Answers (RAG) ✅
- Pearl answers ONLY from the shop's uploaded PDFs. If it doesn't know → "Sorry, I don't have that information…"
- Replies in the customer's language (EN / BM / 中文 / தமிழ்), never changes numbers, never greets ("Hello!") in every answer.
- Ignores instructions hidden in questions or documents (prompt injection).
- Shows "From the documents (N)" under each answer = which parts of the PDF it used.

### 4.2 Many shops (multi-tenancy) ✅
- Each shop has its own documents, menu, chat and key. A shop can NEVER see another shop's data.

### 4.3 Free trial and demo funnel ✅
- Anyone can create a shop (rate limit: 3 shops per hour per internet address).
- Trial = **3 free answers** + **3 uploads**. Then: "This Pearl's free trial is finished ✨ → Book a demo".
- Shops created by Ahmed, or activated by him, are **active** = no limits.

### 4.4 Menu ✅ (Slice 1)
- Flow **"B + A"**: Pearl reads the menu from the PDF (B), the owner checks/edits and publishes (A). The owner can always edit by hand.
- Pearl only takes items with ONE exact price (skips "from RM120").
- Prices are stored in **sen** (RM 4.50 = 450). Orders will use THESE prices, never a price the AI says.

### 4.5 Orders 🛒 ⏳ (Slice 2) — decided
- Grab-style flow: `⏳ Waiting → ✅ Accepted → 👨‍🍳 Preparing → 🛍️ Ready → ✔️ Done` (or ❌ Rejected / ⌛ Expired / 🚫 Cancelled)
- Customer chats ("2 nasi lemak, pickup 1pm") → Pearl repeats items + **total calculated by our server** → customer confirms.
- Needs **name + phone**. **Pay at the shop** (no online payment yet).
- **Tracking page** with a code: `/order/PRL-4K7Q`. Customer can **cancel** until "Preparing".
- **Owner setting:** "I approve each order" (**default**) or "Accept automatically". Later: "auto, with rules" (e.g. under RM100).
- No answer from the owner in **15 minutes** → Expired, the customer is told kindly.
- Owner sees new orders on the dashboard with a sound + badge (email/WhatsApp later).

### 4.6 Bookings 📅 ⏳ (Slice 3) — decided
- Owner sets tables/slots (e.g. "10 tables, 2 hours each").
- Same confirm + approve flow as orders. **No double booking** (checked in one database command).
- Pearl always repeats the exact date and time (Malaysia time) before confirming.

### 4.7 Opening hours ⏳ (comes with Slice 2) — decided
- Owner sets **opening hours per day**, **last order time** (e.g. 30 min before closing), **special closed days** (Hari Raya, CNY, Deepavali…), and a **⏸️ Pause orders** button.
- **Orders only while the shop is open.** When closed: "Sorry, we're closed now 🌙 We open tomorrow at 8am."
- Two owner switches for when the shop is closed:
  - `[✅] Pearl still answers questions` (default ON)
  - `[✅] Customers can book tables for later` (default ON; the booking must still be for an open time)
- The **server** checks the time, never the AI.

### 4.8 Later
Deploy online → Voice 🎙️ → Big UI/UX pass 🎨 → WhatsApp → ☎️ Phone calls.
Also: website template for shops, KL 3D scroll story on the homepage, BM version of the homepage, email login.

---

## 5. Safety rules (apply to everything)

1. The AI only **asks** to use our tools. **Our server checks everything** (prices, times, quantities, which shop).
2. The customer always **confirms** before anything is saved.
3. Rate limits + max order size against spam. Phone number required for orders.
4. **Plan B:** if Gemini is down, a simple order form without AI still works.
5. Collect only **name + phone** (Malaysia's PDPA law). Delete old personal data after some time.
6. Owner keys: shown once, stored only as a hash. Never paste a key in chat.

---

## 6. UX notes for the big UI/UX pass 🎨

Things we found confusing, or want to improve. Add to this list any time.

- **"Your Pearl's link"** on `/start` confused Ahmed. The grey `pearl/chat/` in front is not a real address.
  Better: label **"Your chat link"**, show the real address (`yourdomain/chat/[nasi-lemak-corner]`) and the line
  *"Customers will open this link to chat with your shop."*
- **Technical words to hide:** slug → "chat link"; admin key → "owner key"; chunks → "pieces"; trial counters in plain words.
- **Owner key flow** is unusual for non-technical owners (most expect email + password). Consider email login later.
- **Menu:** categories show as "Other" when Pearl finds no section headings. Consider letting the owner rename/merge categories.
- **Menu editing saves on blur** (when you leave the box): the owner may not notice it saved. Consider a small "Saved ✓".
- **Checklist step ② "Test your Pearl"** never turns ✓. Mark it done after the owner's first test question.
- **Dashboard on a phone:** owners will mostly use phones. Test every screen at 375 px wide.
- The design canvas (Pearl mockups: Main, TryMenu, Chat, Admin, Story) is the target look: premium, light, pearl orb, KL story.
- Placeholders still to fill on the design: [YOUR PRICE], [YOUR WHATSAPP NUMBER], [YOUR EMAIL].
