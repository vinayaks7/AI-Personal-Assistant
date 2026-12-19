# WhatsApp Cloud API setup

This guide connects the backend to the Meta WhatsApp Cloud API using Meta's test phone number. Never put real values in the repository. Store them only in `backend/.env`.

## 1. Meta developer account and test number
1. Go to the [Meta for Developers](https://developers.facebook.com/) portal and create or sign in to an app of type **Business**.
2. Add the **WhatsApp** product to the app.
3. Open **WhatsApp > API Setup**. Meta provides a test phone number and a temporary access token. The test number can message only the recipients you add to the allowed list.

## 2. Where each value comes from
| Setting | Where to find it |
|---|---|
| `WHATSAPP_ACCESS_TOKEN` | **API Setup**, "Temporary access token" (short-lived). For longer runs, create a System User token with `whatsapp_business_messaging` permission. |
| `WHATSAPP_PHONE_NUMBER_ID` | **API Setup**, under the "From" phone number selector |
| `WHATSAPP_BUSINESS_ACCOUNT_ID` | **API Setup**, "WhatsApp Business Account ID" |
| `WHATSAPP_APP_SECRET` | **App settings > Basic**, "App secret" (click Show) |
| `WHATSAPP_VERIFY_TOKEN` | Any random string you choose. Enter the same value in Meta when you set up the webhook. |
| `WHATSAPP_API_VERSION` | The Graph API version shown in the **API Setup** request examples (for example `v23.0`). |

## 3. Configure the backend
Copy the placeholders from `backend/.env.example` into `backend/.env` and fill in the values from step 2. Do not commit `.env`.

Settings are read at startup. Restart the server after changing them.

## 4. Link a test recipient
Incoming messages are linked to an account only when a staff user sets the phone number.
1. Create a Django superuser if you do not have one: `venv/bin/python manage.py createsuperuser`.
2. Open `/admin/`, go to **User profiles**, and set `phone_number` to the recipient in E.164 format (for example `+14155550123`).
3. Add that same number to the allowed recipients under **API Setup > To**. Meta requires this for the test number.

The API never lets users set their own phone number.

## 5. Run locally
From `backend/`:
```bash
venv/bin/python manage.py migrate
venv/bin/python manage.py runserver
```

## 6. Expose the webhook over HTTPS
Meta needs a public HTTPS URL. For local testing, use a tunnel such as ngrok or Cloudflare Tunnel:
```bash
ngrok http 8000
```
The callback URL is `https://<your-tunnel-host>/api/v1/whatsapp/webhook/`.

## 7. Register the webhook in Meta
1. Open **WhatsApp > Configuration > Webhook** and click **Edit**.
2. Enter the callback URL from step 6 and the `WHATSAPP_VERIFY_TOKEN` value.
3. Click **Verify and save**. Meta sends a GET request, and the backend returns the challenge when the token matches.
4. Under **Webhook fields**, subscribe to **messages**.

## 8. Test inbound messages
From the recipient phone, send a text message to the test number. The backend stores it as an inbound `WhatsAppMessage`. If the sender is linked (step 4), an activity entry is also recorded. Verify in `/admin/whatsapp/whatsappmessage/`.

## 9. Test outbound messages
Run this from `backend/`. Do not add it to any scheduler yet:
```bash
venv/bin/python manage.py send_test_whatsapp_message --to +14155550123 --message "Test from the accountability manager"
```
On success the command prints the Meta message ID. Delivery and read receipts arrive through the webhook and update the stored status.

## 10. Troubleshooting
| Symptom | Likely cause |
|---|---|
| Verify and save fails in Meta | `WHATSAPP_VERIFY_TOKEN` does not match, or the tunnel is not running. |
| Webhook returns 503 | `WHATSAPP_APP_SECRET` is empty. Set it and restart. |
| Webhook returns 403 on events | App secret is wrong, or the request did not come from Meta. |
| Command reports `Missing configuration` | One of the `WHATSAPP_*` values is empty. The message names the missing setting. |
| Command reports HTTP 401 | Access token expired. Generate a new one. |
| Command reports HTTP 400 about recipients | The recipient is not on the allowed list for the test number. |
| Inbound message has no user | The sender's number is not set on any profile in E.164 format. |

## 11. Credential safety
- Keep all values in `backend/.env`. Never commit that file.
- Rotate the access token and app secret if they are shared or pasted anywhere.
- Logs never include the access token. Do not add logging of request headers.
- Use the test number only. Do not connect a personal WhatsApp number to this integration.
