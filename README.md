# Paisa Aaya

**A free phone app that tells a shopkeeper whether a UPI payment really arrived, and catches fake payment screenshots.**

Track: FinTech and Commerce. Platform: Android, with all processing on the device.

## The problem

A customer shows a "payment successful" screen and the shopkeeper hands over the goods. Fake-payment apps and screenshot generators copy GPay, PhonePe and Paytm screens exactly, so the money never arrives. A screenshot is only a claim, not proof.

Soundboxes help, but they carry a monthly rent and mainly serve merchant QR accounts. People who receive money on a personal account, such as delivery agents, cab drivers, tailors and online sellers, are left out. Two other tricks also go unchecked: showing a real old screenshot again, and "I sent money by mistake, please refund me."

## What it does

1. **Announces payments.** It reads bank credit alerts on the shopkeeper's own phone and speaks each one in their language.
2. **Checks a customer's screen.** The shopkeeper points the camera at the customer's payment screen. On-device text recognition reads the amount and reference number and compares them with real credits. The result is green, amber or red.
3. **Blocks replays.** A real credit can only be used for one sale, so showing the same genuine screenshot twice fails.
4. **Guards refunds.** Before returning money, the shopkeeper sees whether a matching credit actually arrived.
5. **Keeps a daily ledger.** Received payments are totalled automatically, giving a clean income record.

## Verdicts

| Verdict | Colour | Meaning |
|---|---|---|
| `VERIFIED` | Green | Amount and reference match a real, unused credit |
| `POSSIBLE` | Amber | Amount matches a recent credit but the reference could not be read. Check the bank app |
| `AMOUNT_MISMATCH` | Red | The reference is real but the amount on the screen was changed |
| `ALREADY_USED` | Red | That real payment was already used for an earlier sale |
| `NOT_RECEIVED_YET` | Red | Nothing matches. This may be a bank delay, so the app says "check your bank app", never "fraud" |

## Flow

```mermaid
flowchart TD
    A["Customer pays by UPI"] --> B["Bank sends credit alert to shopkeeper's phone"]
    B --> C{"Sender is a known bank header?"}
    C -- "No: phone number or unknown name" --> X["Ignore alert"]
    C -- "Yes" --> D["Parse amount, reference, time"]
    D --> E[("Local credit store")]
    D --> F["Speak: Rs 250 received"]

    G["Customer shows payment screen"] --> H["Shopkeeper scans it with camera"]
    H --> I["On-device OCR reads amount and reference"]
    I --> J{"Reference matches a real credit?"}
    J -- "No" --> K{"Recent credit with same amount?"}
    K -- "Yes" --> L["AMBER: Possible. Check bank app"]
    K -- "No" --> M["RED: Not received yet"]
    J -- "Yes" --> N{"Amount matches?"}
    N -- "No" --> O["RED: Amount mismatch"]
    N -- "Yes" --> P{"Credit already used?"}
    P -- "Yes" --> Q["RED: Already used"]
    P -- "No" --> R["GREEN: Verified"]
    E --> J
    R --> S["Shopkeeper confirms sale"]
    S --> T["Mark credit as used and add to daily ledger"]
```

## Architecture

Everything runs on the phone. There is no server, no account and no cloud call, so payment data never leaves the device and the app works offline.

```mermaid
flowchart LR
    subgraph SRC["Sources on the phone"]
        SMS["Bank SMS receiver"]
        NOTI["Notification listener: bank and UPI apps"]
        CAM["CameraX preview"]
    end

    subgraph AI["On-device intelligence"]
        TRUST["Sender check: trusted bank headers only"]
        PARSE["Alert parser"]
        OCR["ML Kit text recognition"]
        CLAIM["Claim extractor: amount, reference"]
    end

    subgraph CORE["Core logic (this repo)"]
        STORE[("Credit store: encrypted Room database")]
        MATCH["Matcher and replay guard"]
    end

    subgraph OUT["Output"]
        TTS["Voice: Android text-to-speech, Hindi and English"]
        UI["Green, amber, red result screen"]
        LEDGER["Daily ledger and export"]
    end

    SMS --> TRUST
    NOTI --> TRUST
    TRUST --> PARSE --> STORE
    PARSE --> TTS
    CAM --> OCR --> CLAIM --> MATCH
    STORE <--> MATCH
    MATCH --> UI
    MATCH --> TTS
    STORE --> LEDGER
```

## Screenshot check, step by step

```mermaid
sequenceDiagram
    participant C as Customer
    participant S as Shopkeeper
    participant App as Paisa Aaya
    participant DB as Credit store

    C->>S: Shows payment screen
    S->>App: Scans screen with camera
    App->>App: OCR reads amount and reference
    App->>DB: Find credit with this reference
    DB-->>App: Credit, or nothing
    alt Credit found, amount matches, unused
        App-->>S: GREEN Verified, speaks "Rs 250 received"
        S->>App: Confirms sale
        App->>DB: Mark credit as used
    else Credit found but already used
        App-->>S: RED Already used
    else Credit found but amount differs
        App-->>S: RED Amount mismatch
    else Nothing found
        App-->>S: RED Not received yet, check bank app
    end
```

## Why these design choices

- **The screen is never trusted.** Only a credit the bank reported can produce a green result.
- **Spoofed alerts are ignored.** Alerts must come from a bank-style sender header such as `VM-HDFCBK`. A text from a normal phone number is rejected, so a customer cannot send a fake "credited" message.
- **The phone's own clock is used.** The received time comes from the shopkeeper's phone when the alert arrives, not from anything the customer shows.
- **Delays are not accusations.** A slow bank alert produces "check your bank app", not "fraud".
- **Privacy by default.** Data stays on the device.

## What is built so far

This repo holds the reference implementation of the core logic, written in Python so it can be tested quickly. The Android app will run the same logic in Kotlin.

| Part | Status |
|---|---|
| Bank alert parser and sender check (`core/parser.py`) | Done, tested |
| Screen claim extraction and matcher, including replay guard (`core/matcher.py`) | Done, tested |
| 15 unit tests (`tests/`) | Passing |
| Terminal demo (`demo.py`) | Done |
| Android app: notification listener, CameraX, ML Kit OCR, TTS, Room | Planned |
| Testing with real shopkeepers | Planned |

Run it:

```bash
python3 -m unittest discover -s tests -t . -v
python3 demo.py
```

No packages need installing.

## Roadmap

1. **Week 1:** Kotlin port of the parser and matcher. Notification listener and voice announcements.
2. **Week 2:** CameraX scanning with ML Kit text recognition. Test against screenshots from the main UPI apps.
3. **Week 3:** Daily ledger, Hindi and English voice, and trials with 5 to 10 shopkeepers.

## Known limits

- **Store distribution:** Google Play restricts SMS permissions for published apps. The app uses the notification listener first and treats SMS reading as a fallback for direct installs.
- **OCR errors:** if the reference number cannot be read, the result is amber, never green.
- **Scope:** the app verifies that money arrived. It does not stop fraud against customers.
- **Bank formats:** version 1 supports a fixed set of common bank alert formats and is extended per bank.

## Team

Add your team name and members here.

## Licence

MIT. See `LICENSE`.
