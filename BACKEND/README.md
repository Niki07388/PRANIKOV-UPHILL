# Backend Setup: Twilio SMS & OTP

This backend integrates Twilio for sending SMS and OTP codes, and exposes a webhook to receive inbound messages.

## Requirements

- Python virtual environment is present at `.venv/`
- Installed dependencies: `twilio` (already installed)

## Environment Variables

Set the following environment variables before running the backend:

- `TWILIO_ACCOUNT_SID` — Your Twilio Account SID
- `TWILIO_AUTH_TOKEN` — Your Twilio Auth Token
- `TWILIO_PHONE_NUMBER` — Your Twilio phone number (e.g. `+15551234567`), OR
- `TWILIO_MESSAGING_SERVICE_SID` — Twilio Messaging Service SID (preferred)
- `DEFAULT_COUNTRY_CODE` — Optional default country code (e.g. `1` or `+91`) for normalizing non-`+` dial strings
- `OTP_DEV_MODE` — Set to `true` to print OTP in logs and return it in API response (do not use in production)

## Endpoints

- `POST /api/phone/send-otp` — Generates a 6-digit OTP and sends via Twilio SMS in production; in dev mode returns `{ devOtp }`.
- `POST /api/phone/verify-otp` — Verifies the OTP and marks the user’s phone as verified.
- `POST /api/twilio/inbound` — Webhook for inbound SMS from Twilio; logs message for now.
- `POST /api/messages/send` — Admin-only endpoint to send an arbitrary SMS (`{ to, body }`).

### Agents & Conversations

- `GET /api/agents` — List users with role `agent` (admin/agent only).
- `GET /api/conversations` — List conversations: admin sees all; agent sees assigned and unassigned; patients see their own.
- `POST /api/conversations/{conversationId}/assign` — Assign a conversation to an agent (default self).
- `GET /api/conversations/{conversationId}/messages` — List messages in a conversation.
- `POST /api/conversations/{conversationId}/reply` — Agent reply via SMS; records outbound message.

## Twilio Console Setup

1. Buy/assign a phone number or create a Messaging Service.
2. Point the inbound SMS webhook to `http://<your-backend-host>/api/twilio/inbound`.
3. Ensure your backend host is publicly reachable if testing inbound SMS (use a tunnel like ngrok if needed).

### Notes on Conversations

- Inbound SMS to the webhook will create a new `Conversation` if none exists for the sender, and log the message.
- Outbound admin/agent sends are linked to existing conversation by phone, or create a new one if missing.

## Notes

- Phone numbers are normalized to E.164 format. If users enter local numbers without a `+` prefix, the code will prepend `DEFAULT_COUNTRY_CODE` if set; otherwise it prefixes `+`.
- If `TWILIO_*` variables are missing in production, OTP send will fail with an error.