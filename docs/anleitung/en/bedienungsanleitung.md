---
title: "tapGrid – User Guide"
subtitle: "For employees, HR and administrators"
---

<!-- Automatisch erzeugt aus docs/anleitung/de/bedienungsanleitung.md und i18n/anleitung_bedienung.csv – nicht hier bearbeiten (tools/sprachen.py anleitungen) -->


## 1. Overview

tapGrid consists of two parts: the **terminal** at the entrance, where you clock in and out with your card, and the **web interface**, where you view and export your times and submit requests. Both use the same data; an entry made at the terminal is visible on the web immediately.

### Roles

Every user has exactly one role. Higher roles can do everything the roles below them can do.

| Role | Who | Additional permissions |
| --- | --- | --- |
| Employee | all staff | view and export own times, totals, balance and leave; submit correction and leave requests |
| Employee with self-recording | field service, working from home, installation | enter own clock-in/clock-out times directly, without a request; the entries count immediately and are marked as “not validated” until HR has validated them |
| Human resources (HR) | HR, team leads | manage all employees (except administrators), assign cards, correct entries, validate self-recorded times, maintain absences and holidays, decide on requests, see attendance, export for everyone |
| Administrator | IT / management | assign the HR and admin roles, edit administrators, deactivate employees, manage terminals, settings, audit log, backup |

### Logging in

1. Open the address of the terminal in the browser, e.g. `https://tapgrid.local` or `https://<IP address>` (ask your administration).
2. Enter username and password, click **Log in**.
3. On the first login the system asks you to set your own password (at least 8 characters).

The connection is encrypted (HTTPS). If the browser reports “Your connection is not private” on the first visit, IT has not yet installed the tapGrid root certificate on this PC. In that case do not simply confirm the warning, inform IT instead.

After 30 minutes without activity you are logged out automatically. After three wrong passwords, logging in is blocked for a short time; the waiting time grows with every further failed attempt (at most 5 minutes).

![Figure 1: Login page](../bilder/en/bild01.png)

### Language

At the very bottom of every page you see the available languages, e.g. “Deutsch · English”. One click switches the web interface; logged-in users keep their choice permanently. Without a choice of your own, tapGrid follows the language setting of the browser and otherwise the default language set by the administrator. Exports (PDF, Excel, CSV) appear in the selected language; the date format and decimal separator adapt as well. The language of the terminals is set by the administrator (section 5.3).

## 2. Terminal: clocking in and out

To clock in or out, hold your card or key fob flat against the card symbol below the screen until you hear the tone (less than 1 second). The terminal decides by itself: the first entry is **clock in**, the next one **clock out**, then clock in again, and so on. There is no button to choose.

When idle, the terminal shows the time, the date and the hint “Please hold your card here”. The arrows point down to the card symbol.

![Figure 2: Terminal when idle](../bilder/en/bild02.png)

After holding the card, a coloured message appears for about 5 seconds with your name, the recorded time, your working time today and your flexitime balance. Tapping the screen closes the message immediately.

![Figure 3: Messages on the terminal (clock in, clock out, already recorded, unknown card)](../bilder/en/bild03.png)

| Colour | Picture | Message | Sound | LED | Meaning |
| --- | --- | --- | --- | --- | --- |
| Green | Arrow into the open door | IN 07:42 | 1 short beep | green on | Start of work booked |
| Blue | Arrow away from the closed door | OUT 16:31 | 2 short beeps | green flashes 2× | End of work booked |
| Yellow | Clock | Already booked | 1 soft beep | green flickers | Card presented again within 60 seconds; nothing was booked |
| Orange | Wi-Fi crossed out | Saved | 1 soft beep | green flickers | Server not reachable, booking will be sent later (see below) |
| Red | Card with question mark | Unknown card | long tone | red on | Card is not assigned to anyone; report to HR and quote the UID shown |
| Red | Card with X | Card blocked | long tone | red on | Card has been blocked; report to HR |
| Red | Warning triangle | Error | long tone | red on | other error, the text states the reason |

The pictures look the same on the touch screen and the colour display, so the message can be recognised at a glance without reading. The two-line LCD shows text only.

### Breaks

For a break, clock **Clock out** and then **Clock in** again. Clocked breaks are counted. If you do not clock, the statutory break is deducted automatically: 30 minutes over 6 hours, 45 minutes over 9 hours (§ 4 German Working Hours Act). Breaks you have already clocked count towards this. On days marked as an **installation job**, no break is deducted automatically (3.8).

### Forgot to clock

If you did not clock in the morning or in the evening, request the missing entry in the web interface under **Requests** (section 3.4). A “clock in” without “clock out” that is older than 16 hours counts as forgotten: the next card then records “clock in” again, and the previous day is marked with ⚠ “Clock-out missing”.

### Notes for the administration

- Restart the terminal: tap the top left corner of the screen 5 times quickly; it restarts after 3 seconds. To stop it for maintenance, see the setup guide, section 7.3.
- Line at the bottom of the idle screen: state of the card reader (e.g. “RFID reader ready” or an error message).

### Server not reachable

Further terminals (e.g. in the workshop or warehouse) book via the network at the central server. If the connection is briefly interrupted, the terminal shows an orange “SAVED” message: the booking is buffered and submitted automatically as soon as the server is reachable again. Whether it becomes “clock in” or “clock out” is then decided by the server. In the monthly view the booking appears in purple with the note “submitted after being offline”.

![Figure 3a: Terminal without server connection](../bilder/en/bild3a.png)

As long as the connection is missing, the idle screen shows “Server NOT reachable” at the bottom. Please inform IT if the problem lasts longer: buffered entries are lost if the terminal loses power and must then be added by request.

### Terminal with two-line display (LCD 1602)

Some terminals have a small two-line display instead of the touch screen. Operation, LED colours and sounds are the same. After holding the card, the display shows two pages one after the other (2.5 seconds each): first type, time and name, then today's working time and the balance.

![Figure 3b: Messages on the LCD terminal](../bilder/en/bild3b.png)

## 3. Employees

As an employee you see three menu items at the top: **Overview**, **My times** and **Requests**. On the right are your name, your role, **Password** and **Log out**.

### 3.1 Overview

The start page shows at a glance where you stand.

![Figure 4: Overview of an employee](../bilder/en/bild04.png)

| Tile | Content |
| --- | --- |
| Status | Present (green dot) or Absent, with the last entry |
| Today (net) | today's working time after break deduction; “running” while you are clocked in |
| This week | working time plus credits (leave, sick) of the current week, below it the weekly target |
| This month | actual time of the month, target to date and the difference |
| Flexitime balance | your time account since your start date including carry-over; red = minus hours |
| Leave | remaining days in the year; entitlement, taken and already planned |

If entries are missing in the current month, a yellow notice with a link to the requests appears.

### 3.2 My times

This page shows one month day by day. Use ◀ and ▶ to page through the months, or jump directly via the month field.

![Figure 5: Monthly view “My times”](../bilder/en/bild05.png)

| Column | Meaning |
| --- | --- |
| Entries | ▶ = clock in (green), ■ = clock out (orange), purple = corrected by HR or added by request; hovering shows the reason |
| Gross | time between clock in and clock out |
| Break | clocked breaks (gaps between clock out and clock in) |
| Deduction | break deducted automatically according to the Working Hours Act |
| Net | gross minus deduction = working time counted |
| Target | daily target (weekly hours ÷ working days); 0 on holidays and days off |
| Diff. | net + credit − target; green = plus, red = minus |
| Remark | Holiday, absence (vacation, sick …), 🔧 installation, warnings such as ⚠ “Clock-out missing after 07:52” and – if orders are switched on – “Orders 8.00 of 8.50” (red as long as time is still unassigned) |
| Day | opens the day page: mark an installation job and distribute hours to orders (3.8) |

Weekends are grey, holidays light blue, and today has a blue bar on the left. The tiles above the table summarise the month; “Balance at month end” is your time account on the last day of the month.

### 3.3 Exporting times

The export is located directly above the monthly table.

![Figure 6: Export bar](../bilder/en/bild06.png)

1. Choose **From** and **To** (preset to the month shown, at most 400 days).
2. Choose the **format**:
   - **PDF (record)**: monthly record in landscape format with totals, balance and signature fields; for filing or signing.
   - **Excel**: hours as decimal numbers (8.50 = 8 h 30 min), for further calculations.
   - **CSV**: hours in the configured format (default decimal, e.g. 7.75) plus a net decimal column, semicolon-separated; opens in Excel with umlauts.
3. Click **Export**; the file is downloaded.

**Print** prints the page as shown, without menu and forms.

### 3.4 Submitting requests

On the **Requests** page you request missing entries and absences. HR decides on them; nothing is recorded until the request is approved.

![Figure 7: Submitting requests and following their status](../bilder/en/bild07.png)

**Add an entry** (left), e.g. if you forgot to clock out:

1. Enter date and time, choose the type **Clock in** or **Clock out**.
2. Enter a reason (required), click **Submit request**.

**Leave / absence** (right):

1. Choose the from and to dates; weekends and public holidays are skipped automatically.
2. Choose the type: leave, special leave, vocational school/training or flexitime (time off in lieu, deducted from the balance).
3. Optionally add a remark, then **Submit request**.

Sick notes are entered by HR. At the bottom under **My requests** you see the status (open, approved, rejected) with the person who processed it and the reply. You can delete open requests with **Withdraw**.

### 3.5 Changing password and language

Click **Password** at the top right, enter the current password and the new password twice (at least 8 characters), **Save**. Forgot your password: HR or the administrator sets a new initial password; you choose your own again at the next login.

Below that you set your **language**. “Same as browser / system default” removes your own choice again.

![Figure 8: Changing password and language](../bilder/en/bild08.png)

### 3.6 Recording times yourself (role “self-recording”)

Employees with the role **Employee with self-recording** also have the menu item **Record time**. There they enter their times themselves, without a request, e.g. in field service, on installation jobs or when working from home. They can still clock in and out at the terminal as usual.

![Figure 8a: Recording time](../bilder/en/bild8a.png)

- **Clock now** (today only): optionally enter a note and click **Clock in** or **Clock out**. The time is taken from the server.
- **Add**: choose the day with ◀ ▶ or the date field, enter time, type and note, **Add**. Days in the future are blocked.
- **Change or delete**: only possible for your own entries that have not yet been validated.

All self-recorded entries count immediately in the daily and monthly totals and the balance. Until HR has checked them, they are marked with a dashed outline as **not validated**, in the export with “?” after the time or “not validated” in the notes. If HR rejects an entry, it disappears from the calculation; the reason is shown in HR's day view and in the audit log. At the bottom of the page, **All entries not yet validated** lists everything that is still open.

### 3.7 Clocking with your phone (field work, home office, assembly)

If HR has set it up for you, you can clock in and out with your phone while away. The phone needs **no internet** for this: every entry is stored on the phone and transferred as soon as it is back on the **company Wi-Fi**. There is no connection to the server from outside.

**Set up once (on the company Wi-Fi):**

1. IT installs the company certificate on the phone (see setup guide, chapter 14). Without the certificate the page reports that it “needs a secure connection”.
2. HR gives you a **pairing code** (8 characters, valid for 24 hours) and the address, e.g. `https://192.168.178.50/mobil/`.
3. Open the address – Android: in **Chrome**, iPhone: in **Safari** – enter the code and tap **Pair**. “Paired for …” with your name appears at the top.
4. Add the page to the home screen (Chrome: ⋮ → **Add to Home screen**; Safari: Share □↑ → **Add to Home Screen**). It then opens like an app, even without a network.

![Figure 8b: Pairing the phone](../bilder/en/bild22.png){width=40%}

![Figure 8c: Clocked and transferred](../bilder/en/bild23.png){width=30%}

**Clocking:** open the app and tap **Clock in** or **Clock out**. “Next entry” shows what comes next. There are three ways:

- **Button** in the app, as above.
- **NFC tag (Android):** tap **Read NFC tag**, then hold the tag (e.g. your company card) to the phone. Clock-in and clock-out alternate.
- **Tag that opens the app (Android and iPhone):** **Write tag** (Android) writes an NFC sticker so that tapping it opens the app and records an entry right away. On the iPhone, IT sets up a shortcut for this (chapter 14).

**Choose an order** (if your company has orders switched on): Before **Clock in**, pick an order from the list. The time until the next **Clock out** is credited to this order; below the button you see which order is running. If you move to another order at the same customer, choose the new order and tap **Switch order** – this books clock-out and immediately clock-in again. You can clock in and out as often as you like per day. The choice is optional: time without an order is assigned later on the day page (3.8). The list is refreshed from the server with every transfer and is therefore also available offline.

Every entry is stored with the **local time**. On an assembly job in Shanghai, the time sheet therefore shows 07:30 local time, not 00:30 German time; the duration is still calculated correctly, even if you change time zones while travelling. In **My times** such entries are marked with 🌐.

**Without network:** The booking appears under **not yet transferred**. Back on the company Wi-Fi, open the app once (or tap **Transfer now**); afterwards the number is back at 0 and **today** and **balance** are up to date. While the app is open it retries every minute by itself. If the usual address does not answer, the app tries all addresses the server last reported plus those entered by hand (**Another server address**, e.g. the IP address of a notebook on the phone hotspot – it is shown in tapGrid under **Mobile clocking**).

**Transfer as file:** If there is no shared network with the server, tap **Transfer as file**. The app creates a signed file with all bookings not yet transferred and offers it for sharing (mail, messenger, cloud) or saves it as a download. HR or you yourself import it under **Mobile clocking → Import file from phone** (4.11). The bookings stay on the phone until they are confirmed via Wi-Fi or you tap **Delete exported** after the import; the server recognises bookings imported twice or additionally transferred via Wi-Fi and takes them over only once.

![Figure 8d: Recorded without a network – the entry waits on the phone](../bilder/en/bild24.png){width=30%}

**Please note:**

- **Do not clear the page's browser data** and do not uninstall the app while anything is “not yet transferred” – otherwise those entries are lost and must be added via a request.
- **Do not set the phone's clock manually.** Keep automatic time and time zone switched on; the server detects changed clocks, and the entries then go to HR for review.
- **iPhone:** open the app at least once a week, or use it from the home screen, otherwise Safari may delete its data.
- **Phone lost or replaced:** tell HR right away. HR blocks the old phone and gives you a new pairing code. Entries that were still on the old phone have to be added via a request.
- Times recorded on mobile count immediately. HR spot-checks them; anything conspicuous (e.g. a changed clock) is listed as **not validated** for review.

### 3.8 Installation jobs and distributing hours to orders

In the monthly view (3.2) the **Day** link at the end of each row leads to the day page. There you add two things the terminal cannot know:

![Figure 25: Day page with installation job and hours per order](../bilder/en/bild25.png)

**Installation job:** tick the box and click **Save** if you were on an installation job or in the field that day. Then no break is deducted automatically; the time between clock-in and clock-out minus clocked breaks counts. The break requirement of the Working Hours Act also applies on installation jobs – take your breaks and clock them, or follow your company's arrangement. Whether you may tick the box yourself is set by the administrator (5.3); otherwise HR marks the day. Every change is logged, and HR can remove the marking at any time.

**Hours per order** (only if your company has switched it on): choose the order from the list, enter the duration and click **Add**. The duration can be entered as `2:30` or `2.5` (hours). You can split a day across any number of orders; the tile at the top shows how much is still open. If nothing is assigned yet, the full net time is already in the field. Delete a wrong row with **Delete** and enter it again.

- The assignment changes neither your bookings nor your balance; it only shows what the time was used for.
- Hours can be entered for today and past days, not in advance.
- Only open orders appear in the list. If an order is missing, contact HR.
- Rows marked **⏱ clocked** come from blocks you clocked on the phone with an order (3.7). They are calculated from the bookings and change with them; to change one, correct the booking, not the row.
- If you assign more than you worked, you see a red notice; it is saved anyway so nothing is lost. Please check whether a booking is missing.

## 4. Human resources (HR)

HR has all functions of employees (for their own times) plus the menu items **Attendance**, **Employees**, **Review requests**, **Validation**, **Mobile clocking**, **Cards** and **Holidays**. HR cannot edit administrators and cannot approve its own requests.

### 4.1 Overview

Below the personal tiles is the **Administration** area with counters: how many employees are present right now, how many requests are open, how many entries are waiting for validation and how many unknown cards were read at the terminal. A click leads to the matching page.

![Figure 9: Overview for HR with administration counters](../bilder/en/bild09.png)

### 4.2 Attendance

The list shows all active employees with their status (green dot = present), last entry and any absence today. **refresh** loads the current state, e.g. for an evacuation list. A click on a name opens that person's times.

![Figure 10: Attendance list](../bilder/en/bild10.png)

### 4.3 Managing employees

**Employees** lists all users with employee number, role, card, weekly target and current balance. Inactive users appear in grey.

![Figure 11: Employee list](../bilder/en/bild11.png)

Creating a new employee:

1. Click **+ New employee**.
2. Enter first name, last name, username (login) and an initial password (at least 8 characters). The employee must change it at the first login.
3. Choose the role: HR can assign **Employee**, **Employee with self-recording** or **Human resources**.
4. **Start date / balance start**: the target time counts from this day.
5. Set **Target hours per week**, **Leave days per year** and **Working days**. The daily target is weekly hours ÷ working days (e.g. 20 h on Mon–Wed = 6:40 per day).
6. **Flexitime carry-over**: hours from an old system, e.g. `12.5` or `-3`.
7. Optionally choose a **language** (otherwise the system default applies), assign a card (section 4.4) and **Save**.

![Figure 12: Creating a new employee, below the recently read unknown cards](../bilder/en/bild12.png)

To edit, click **edit** in the list. You set a new password by entering it; leave empty = unchanged. Unticking **active** blocks the login and the card; the times are kept.

### 4.4 Assigning cards

New cards are registered without typing in the number:

1. Hold the new card to the terminal once. It shows “Unknown card” in red with the UID.
2. Open **Cards** in the web interface. The card is listed under **Unknown cards** with time and terminal.
3. Choose the employee in the list and click **Assign**. The next entry with this card counts immediately.

![Figure 13: Unknown and assigned cards](../bilder/en/bild13.png)

Alternatively, when creating or editing an employee, click one of the recently read cards at the bottom; the UID is copied into the field. **Discard** removes cards read by mistake from the list. Lost card: clear the UID field of the employee and save, then assign a new card.

**USB reader at the desk:** with a 13.56 MHz USB reader that types like a keyboard, click into the UID field and place the card on the reader. A decimal number (e.g. `3569595041`) is converted correctly as well; the card then works at all terminals (setup guide 15.5).

### 4.5 Viewing other employees' times

In **My times**, HR sees a list of all employees at the top right. Each row has **edit** on the right for correcting the day. There is also the button **Export all employees** (one PDF with one page per employee, one Excel file with one sheet per employee, or a combined CSV) and a row for entering absences.

![Figure 14: Monthly view of an employee as seen by HR](../bilder/en/bild14.png)

### 4.6 Correcting entries

Use **edit** in the monthly view to open a single day. At the top are net, target and difference, below that all entries.

![Figure 15: Editing a day – the replaced entry stays visible, struck through](../bilder/en/bild15.png)

- **Change**: adjust time or type, enter a reason, click **Change**.
- **Delete**: enter a reason, click **Delete** (e.g. for a double entry).
- **New entry**: enter time, type and reason, **Add**.

A reason is always required. Nothing is overwritten: the original entry remains struck through with “(replaced/deleted)”, the new one shows the source “correction”, the reason and your name. Every change is also recorded in the audit log. Use ◀ and ▶ to switch to the previous or next day.

### 4.7 Entering absences

- **Single day**: in the day view, at the bottom under **Absence on this day**, choose the type, tick **half day** if needed, **Save**. “– none –” removes the absence.
- **Period**: in the employee's monthly view, choose dates and type in the row **Absence from / to**, **Enter**. Weekends, days off and public holidays are skipped; the message states the number of working days entered.

| Type | Effect on the balance |
| --- | --- |
| Leave | the daily target is credited, counts against the leave entitlement |
| Sick | the daily target is credited |
| Special leave | the daily target is credited |
| Vocational school / training | the daily target is credited |
| Flexitime (time off in lieu) | no credit, the day is deducted from the balance |

### 4.8 Reviewing requests

**Review requests** lists all open requests with employee, content and reason. The name leads to the month concerned so that you can check the request first.

![Figure 16: Open and recently processed requests](../bilder/en/bild16.png)

1. Optionally enter a reply (visible to the employee).
2. **Approve**: an entry is recorded with the source “request”, leave for all working days of the period.
3. **Reject**: nothing is recorded, the employee sees status and reply.

### 4.9 Holidays

Statutory public holidays are calculated automatically for the selected federal state. Add regional holidays here (e.g. Assumption Day in Catholic municipalities of Bavaria), company holidays or half days such as Christmas Eve and New Year's Eve. On a half holiday half the daily target applies. Manual entries can be deleted with **remove**.

![Figure 17: Holidays with manual entries for Christmas Eve and New Year's Eve](../bilder/en/bild17.png)

### 4.10 Validating self-recorded times

**Validation** lists all entries of employees with self-recording that nobody has checked yet, one box per employee and day. It shows all entries of the day (open ones dashed), notes, net, target and difference. The number of open entries also appears in the overview under **To validate**.

![Figure 17a: Validating self-recorded times](../bilder/en/bild17a.png)

1. If needed, use **Month** to check the context (e.g. whether a clock-out is missing).
2. Tick the entries to be checked (preselected: all open entries of the day).
3. **Validate selected**: the entries become normal entries, your name and the time are saved.
4. **Reject selected**: enter a reason (required), then click. The entries no longer count but remain traceable with the reason.

Four-eyes principle: your own entries and entries of administrators are always validated by another person; the box then shows a note instead of the buttons. For the same reason HR cannot correct its own entries under **edit**. A colleague or the administrator does that.

You assign the role **Employee with self-recording** in the employee form under **Role**.

### 4.11 Mobile clocking: pairing phones and spot checks

Under **Mobile clocking** (only visible if the administrator has switched it on in the settings) you manage the phones of employees who clock in while away.

![Figure 17b: Mobile clocking – pairing code, paired phones and spot check](../bilder/en/bild17b.png)

**Pair a phone:**

1. At the bottom, choose the employee, enter a name for the phone (e.g. “Galaxy S24”) and click **Create pairing code**.
2. The green box shows the code and the address. Give both to the employee. The code is valid for 24 hours and can be used once; an employee can have several phones.
3. The employee pairs on the company Wi-Fi (3.7). The list then shows **paired** with a date instead of **waiting for pairing**.

**Import file from phone:** If a phone has no connection to the server, the employee brings the file from the app (3.7), e.g. by mail. Choose the file and click **Import**. The server checks the signature of the phone and of every booking exactly as with a Wi-Fi transfer; the message states how many bookings were newly taken over. Bookings already transferred are skipped, a modified file is rejected. Every import is recorded in the log.

**Server addresses:** Below are all addresses under which phones reach the server. If the server changes network (notebook on a phone hotspot), the new address is added automatically and the certificate is renewed within 30 seconds.

**Block:** **block** a lost, sold or replaced phone right away. It can then no longer transfer anything, not even entries still stored on it. **Unblock** reverses this (e.g. phone found again). Create a new code for a new phone.

**How the server checks:** every entry is signed on the phone and chained to the previous one. On transfer, the server checks the signature, that nothing is missing, whether the phone clock was changed, whether the time is before the last transfer, in the future or too old, whether clock-ins and clock-outs alternate and whether a work block is unusually long (limits in the settings, 5.3).

- **Inconspicuous entries** count immediately and are listed here under **Mobile entries – spot check** with the status **new**.
- **Conspicuous entries** count as well, but are also listed as **not validated** under **Validation** (4.10). The reason is in the note, e.g. “recorded on mobile: phone clock was changed”. Hover over **for review** to see it here too.

**Spot check:** for each entry the list shows the **local time** with place and UTC offset (e.g. “Shanghai (UTC+8)”) and next to it the **time at head office**. Clicking the name opens the day for corrections. Tick the entries you checked and click **Mark selected as reviewed**; **show all** also shows those already reviewed. How many you look at is up to your company – e.g. a few days per employee each week, plus all days with anything conspicuous.

**Time zones:** the work day and time follow the local time at the place of work; duration, breaks and balance are calculated in UTC and are therefore correct across time zone changes. In the day view (4.6), mobile entries show the place, and in the export (CSV, Excel, PDF) the notes or remarks column shows “local time Shanghai (UTC+8)”.

### 4.12 Managing and reporting orders

The menu item **Orders** appears as soon as the administrator has switched on “Assign hours to orders” (5.3).

![Figure 26: Creating, importing and closing orders](../bilder/en/bild26.png)

**Create:** enter order number, description and customer and click **Add**. The number must be unique; you can change description and customer in the list at any time and apply them with **Save**.

**Import from the ERP or a spreadsheet:** choose a CSV file and click **Import**. tapGrid recognises semicolon, comma or tab, umlauts in UTF-8 or Windows encoding (Excel “CSV (comma delimited)”) and common column names in the header row:

| Field | recognised column names (examples) |
| --- | --- |
| Order number (required) | Auftragsnummer, Auftragsnr, Nummer, Projekt, Order, Number |
| Description | Bezeichnung, Beschreibung, Titel, Name, Description |
| Customer | Kunde, Kundenname, Customer |
| Status | Status, Aktiv, Offen, Active, Open – “closed”, “done”, “abgeschlossen”, “erledigt” or “0” closes the order |

Without a recognisable header the order is number, description, customer. New numbers are created, existing ones updated; nothing is deleted. The message after the import states how many orders are new, changed or unchanged and which rows had no number. You can repeat the import as often as you like, e.g. every week with the current export from your ERP.

**Close:** remove finished orders from the employees' selection list with **Close**. Hours already assigned are kept; **Reopen** reverses this.

**Orders clocked on the phone:** If an employee chooses an order when clocking in (3.7), the block until clock-out appears automatically as a **⏱ clocked** row on the day page and in the report. If the booking is corrected or rejected, tapGrid recalculates the row. If the order number is unknown on the server (e.g. deleted in the meantime), the booking is taken over without an order and carries a note.

**Distributing hours of other employees:** in an employee's monthly view (4.5) click **Day** – the same page as in 3.8, here also for marking an installation job if employees may not do so themselves.

![Figure 27: Report per order and employee](../bilder/en/bild27.png)

**Report:** **Order report** at the top right or a click on an order number. Choose period, order and employee, then **Show**. On the left are the hours per order with the number of people involved, on the right per employee, below every single assignment with its note; a click on the date opens the day. **Excel** provides one sheet with all assignments (hours as decimals for further calculation) and one sheet with the totals per order, **CSV** the same rows for post-calculation or invoicing in the ERP.

## 5. Administrator

The administrator may do everything HR may do and additionally has the menu items **Settings**, **Terminals** and **Audit log**. Create at least two administrators so that access does not depend on one person.

### 5.1 Assigning roles and managing administrators

In the employee form all roles are available to the administrator, including **Administrator**. The administrator can also edit other administrators and reset their password. Your own role cannot be changed, so that nobody locks themselves out by mistake.

![Figure 18: Editing an employee as administrator, the role list also contains “Administrator”](../bilder/en/bild18.png)

### 5.2 Deactivating employees

In the employee list, administrators see **deactivate** behind every active employee. After a confirmation the login is blocked and the card is released so that it can be reassigned. The time records are not deleted, because working time records must be kept (at least 2 years).

![Figure 19: Employee list with “deactivate”](../bilder/en/bild19.png)

### 5.3 Settings

![Figure 20: Settings and backup](../bilder/en/bild20.png)

| Setting | Effect |
| --- | --- |
| Company name | appears in the header of the web interface, in the PDF record and on the terminal |
| Federal state | determines the automatically calculated public holidays |
| Default language | language of the terminals, the exports and the web interface for users without a choice of their own |
| Greeting on the terminal | text in the blue hint of the idle screen; leave empty and every terminal shows “Please hold your card here” in its language |
| Show hours as | decimal number (default, 7.75 h = 7 hours 45 minutes) or hours:minutes (7:45 h); applies to web interface, exports, terminals and phones. Clock times are always shown as 07:42 |
| “Clock in” without “clock out” counts as forgotten after … hours | default 16; increase accordingly for night shifts longer than 16 h |
| Deduct statutory breaks automatically | on: deduction according to § 4 ArbZG; off: only clocked breaks count |
| Employees may mark their own days as installation jobs | on (default): everyone marks their own days (3.8); off: HR only |
| Assign hours to orders | enables the menu item **Orders** (4.12) and hour distribution on the day page (3.8) |
| Allow mobile clocking with phones | enables the menu item **Mobile clocking** and the phone page `/mobil/` (4.11); off: phones can neither pair nor transfer |
| Single user | for the self-employed with a single user (setup guide 0.6): hides requests, attendance, cards and terminals and allows validating your own bookings. Leave it off in companies – the four-eyes principle applies there |
| Mobile entries older than … days go to review | default 30; older entries are accepted but marked as not validated |
| Work blocks longer than … hours go to review | default 14; longer blocks between clock-in and clock-out go to review |

The terminals pick up company name, greeting and language within a minute. A single terminal can have its own language (entry `sprache` in its `config.ini`, see the setup guide). The setup guide describes in the chapter “Languages” how further languages are added.

### 5.4 Backup

Under **Settings → Download backup** you receive a complete copy of the database as a `.db` file, even while people are clocking at the terminal. Recommendation: back up once a week and keep the copy outside the Pi. To restore, IT replaces the database file on the Pi while the service is stopped.

### 5.5 Audit log

**Audit log** shows the last 500 actions with time, user and details: logins, exports, created and changed employees (with a list of the changed fields), entry corrections with old and new value and reason, absences, card assignments, request decisions, settings and backups.

![Figure 21: Audit log](../bilder/en/bild21.png)

### 5.6 Managing terminals

Besides the terminal on the server, any number of additional terminals can record entries. Each one logs on to the server with its own access key (token). Under **Terminals** you see all terminals with their status: **online** means the terminal has reported within the last 3 minutes. The time of the last report, IP address and software version are shown as well.

![Figure 21a: Terminals, directly after creating a new terminal](../bilder/en/bild21a.png)

Creating a new terminal:

1. Enter a name at the bottom (e.g. “Workshop”), click **Create**.
2. The yellow box shows the ready-made lines for the terminal's `config.ini` with server address and token. **Copy them now**: the token is shown only this once.
3. IT enters the lines on the terminal (see setup guide). After starting, it appears here as online.

- **Block**: the terminal can no longer record entries, immediately, e.g. after theft or when taken out of service. **Unblock** reverses this.
- **New token**: creates a new key, the old one becomes invalid immediately. The `config.ini` on the terminal must then be updated.

In the **Settings**, the **lock time for the same card** applies to all terminals (default 60 seconds).

## 6. Frequently asked questions and troubleshooting

### Terminal and cards

| Problem | Cause | Solution |
| --- | --- | --- |
| Terminal shows red “Unknown card” | card is not assigned to anyone | HR assigns the card under **Cards** (4.4) |
| Terminal shows red “Card blocked” | employee is inactive | HR or admin sets the employee to active again |
| Terminal shows yellow “Already booked” | Card presented again within 60 s | do nothing; a booking is possible again after 60 s |
| Card does not beep | card too far away, at an angle, or not a 13.56 MHz chip (MIFARE) | place the card flat and centred on the symbol; check the status line on the terminal |
| Status line “RFID reader error” | reader not reachable | IT: check wiring and SPI (see README) |
| Terminal shows orange “SAVED” | Server briefly unreachable | do nothing, the booking will be submitted later; inform IT if the fault persists |
| Terminal reports “Terminal not authorised on the server” | terminal blocked or wrong token | admin checks under **Terminals** |

### Times and web interface

| Problem | Cause | Solution |
| --- | --- | --- |
| Wrong entry (clock out instead of clock in) | toggle logic after a forgotten entry | submit a correction request; HR corrects the day |
| Day shows ⚠ “Clock-out missing” | did not clock out in the evening | request “add an entry” with type **Clock out** |
| Minus on a day despite full attendance | break deduction according to the Working Hours Act | check the **Deduction** column; clocked breaks are counted |
| Leave missing in the balance | request still open | check the status under **Requests** |
| Menu item **Record time** missing | role is not “Employee with self-recording” | ask HR |
| Own entry cannot be changed | already validated or not a self-recorded entry | submit a correction request |
| “You are not allowed to open this page” | function belongs to a higher role | ask HR or the administrator |
| “Invalid form token” | page was open too long, session expired | reload the page, log in again if necessary |
| Login blocked | several wrong passwords | wait briefly; ask HR if you forgot your password |
| Phone: “needs a secure connection” | company certificate missing on the phone, or the page was opened with `http://` | IT installs the certificate; open the address with `https://` |
| Phone: “No company Wi-Fi – entries stay stored” | not on the company Wi-Fi, or server off | open the app on the company Wi-Fi; the entries are not lost |
| Phone: “This phone is blocked” / “no longer paired” | HR blocked the phone or removed the pairing | contact HR; add open entries via a request |
| Phone: “Pairing code invalid or expired” | typo, older than 24 h or already used | get a new code from HR |
| Mobile entry shows as “not validated” | the server detected something conspicuous (reason in the note) | HR checks under **Validation** |
| Browser reports “Your connection is not private” | root certificate missing on the PC | IT installs the certificate; do not simply confirm |
| Web interface in the wrong language | browser language or saved choice | choose the language at the bottom of the page or set it under **Password** |

*The screenshots come from a test installation with fictitious employees. The images of the touch terminal and the LCD display are recreated in the design of the terminal program; on the real display fonts and spacing may differ slightly.*
