# Статья 46 (05.12.2026): подключение платёжной системы к Odoo – провайдеры (Stripe, Mollie, PayPal, Adyen, Worldline),
# где платят (портал счёта, payment link, магазин), тестовый режим, webhook-и и их проверка, что происходит после
# оплаты (транзакция → платёж → сверка со счётом), ловушки, свой провайдер (LiqPay и т.п.).
# Факты сверены по исходникам Odoo 17 Community (addons payment, payment_stripe, payment_mollie, payment_paypal,
# account_payment); реальных платежей для статьи не проводили. Языки: en, de, ru, uk; fr/el – английская версия.

PAYMENT_POST = {
    "slug": "odoo-payment-provider-setup-stripe-mollie-paypal-webhooks-test-mode",
    "date": "2026-12-05",
    "tags": ["Odoo", "Payments", "Stripe", "eCommerce", "Integration"],
    "code": {
        "urls": ("Odoo 17 · return and webhook URLs of the standard providers (from the controllers)", """https://erp.example.com/payment/stripe/webhook        # Stripe – created by the button "Generate your webhook"
https://erp.example.com/payment/stripe/return
https://erp.example.com/payment/mollie/webhook        # Mollie – passed with every payment, nothing to set up
https://erp.example.com/payment/mollie/return
https://erp.example.com/payment/paypal/webhook/       # PayPal
https://erp.example.com/payment/paypal/return/
https://erp.example.com/payment/adyen/notification    # Adyen – set in the Adyen Customer Area
https://erp.example.com/payment/worldline/webhook     # Worldline
https://erp.example.com/payment/status                # the page the customer lands on; it polls the transaction state

# the host part comes from the system parameter web.base.url (Settings ‣ Technical ‣ System Parameters)"""),
        "verify": ("python · how Odoo 17 checks a Stripe webhook (payment_stripe/controllers/main.py, shortened)", """webhook_secret = stripe_utils.get_webhook_secret(tx_sudo.provider_id)
if not webhook_secret:
    _logger.warning("ignored webhook event due to undefined webhook secret")
    return                                   # <- no secret: no signature check at all

signature_data = dict(e.split('=') for e in request.httprequest.headers['Stripe-Signature'].split(','))
event_timestamp = int(signature_data.get('t', '0'))
if datetime.utcnow().timestamp() - event_timestamp > 10 * 60:      # older than 10 minutes -> 403
    raise Forbidden()
signed_payload = f'{event_timestamp}.{request.httprequest.data.decode()}'
expected = hmac.new(webhook_secret.encode(), signed_payload.encode(), hashlib.sha256).hexdigest()
if not hmac.compare_digest(signature_data.get('v1', ''), expected):
    raise Forbidden()

# Mollie works the other way round: the webhook only carries the payment id,
# Odoo then asks the Mollie API for the payment - a forged call cannot set a status."""),
        "check": ("bash + SQL · did the notification arrive, what state is the transaction in", """# 1. Odoo log: every provider logs the incoming notification
grep -iE "notification received from (stripe|mollie|paypal)|undefined webhook secret|outdated timestamp|invalid signature" /var/log/odoo/odoo.log | tail

# 2. the last transactions (psql on the Odoo database)
SELECT t.id, t.reference, p.code AS provider, t.state, t.amount, t.provider_reference,
       t.is_post_processed, t.last_state_change
FROM payment_transaction t JOIN payment_provider p ON p.id = t.provider_id
ORDER BY t.id DESC LIMIT 20;
--  state: draft -> pending / authorized -> done | cancel | error
--  done but is_post_processed = false for more than ~10 minutes: look at the cron
--  "Payment: post-process transactions" (Settings ‣ Technical ‣ Scheduled Actions)

# 3. can the provider reach the webhook at all? (from outside, not from the server itself)
curl -s -o /dev/null -w '%{http_code}\\n' -X POST https://erp.example.com/payment/mollie/webhook
# 200 = Odoo answers; 401/403 from nginx (Basic Auth, IP allowlist) = the provider cannot reach it either"""),
        "module": ("python · skeleton of an own provider (example: LiqPay) on the Odoo 17 payment framework", """# helpers (not shown): liqpay_encode(d) = base64(json(d)); liqpay_sign(key, data) = base64(sha1(key + data + key))
# - check the current LiqPay documentation: it names both SHA1 and SHA3-256

# models/payment_provider.py
class PaymentProvider(models.Model):
    _inherit = 'payment.provider'
    code = fields.Selection(selection_add=[('liqpay', "LiqPay")], ondelete={'liqpay': 'set default'})
    liqpay_public_key = fields.Char(required_if_provider='liqpay')
    liqpay_private_key = fields.Char(required_if_provider='liqpay', groups='base.group_system')

# models/payment_transaction.py
class PaymentTransaction(models.Model):
    _inherit = 'payment.transaction'

    def _get_specific_rendering_values(self, processing_values):
        res = super()._get_specific_rendering_values(processing_values)
        if self.provider_code != 'liqpay':
            return res
        data = liqpay_encode({'action': 'pay', 'version': 3, 'public_key': self.provider_id.liqpay_public_key,
                              'amount': self.amount, 'currency': self.currency_id.name,
                              'description': self.reference, 'order_id': self.reference,
                              'result_url': f'{self.provider_id.get_base_url()}/payment/status',
                              'server_url': f'{self.provider_id.get_base_url()}/payment/liqpay/webhook'})
        return {'api_url': 'https://www.liqpay.ua/api/3/checkout', 'data': data,
                'signature': liqpay_sign(self.provider_id.liqpay_private_key, data)}   # used by the redirect form (QWeb)

    def _get_tx_from_notification_data(self, provider_code, notification_data):
        tx = super()._get_tx_from_notification_data(provider_code, notification_data)
        if provider_code != 'liqpay' or len(tx) == 1:
            return tx
        return self.search([('reference', '=', notification_data.get('order_id')), ('provider_code', '=', 'liqpay')])

    def _process_notification_data(self, notification_data):
        super()._process_notification_data(notification_data)
        if self.provider_code != 'liqpay':
            return
        self.provider_reference = notification_data.get('payment_id')
        status = notification_data.get('status')
        if status in ('success', 'sandbox'):
            self._set_done()
        elif status in ('failure', 'error'):
            self._set_error(notification_data.get('err_description') or status)
        elif status == 'reversed':
            self._set_canceled()
        else:
            self._set_pending()

# controllers/main.py
class LiqPayController(http.Controller):
    @http.route('/payment/liqpay/webhook', type='http', auth='public', methods=['POST'], csrf=False)
    def liqpay_webhook(self, data=None, signature=None, **kw):
        provider = request.env['payment.provider'].sudo().search([('code', '=', 'liqpay')], limit=1)
        if not hmac.compare_digest(liqpay_sign(provider.liqpay_private_key, data or ''), signature or ''):
            raise Forbidden()                                    # check the signature BEFORE anything else
        payload = json.loads(base64.b64decode(data))
        request.env['payment.transaction'].sudo()._handle_notification_data('liqpay', payload)
        return ''
# plus: data/ (provider record, redirect form template, payment.method), the amount check, tests in test mode"""),
    },
    "links": [
        ("Odoo 17 documentation: Payment providers", "https://www.odoo.com/documentation/17.0/applications/finance/payment_providers.html"),
        ("Odoo 17 documentation: Stripe", "https://www.odoo.com/documentation/17.0/applications/finance/payment_providers/stripe.html"),
        ("Stripe: test cards", "https://docs.stripe.com/testing"),
        ("Odoo 17 source: payment_stripe controller (webhook check)", "https://github.com/odoo/odoo/blob/17.0/addons/payment_stripe/controllers/main.py"),
        ("Blog: How Odoo connects business processes (quote-to-cash)", "@blog:odoo-connect-business-processes-quote-to-cash-procure-to-pay-interfaces"),
        ("Blog: Odoo and DATEV step by step", "@blog:odoo-datev-export-step-by-step-community-enterprise"),
    ],
    "t": {},
}


def _d(title, summary, intro, note, h, which_p, which_table, where_ul, steps, urls_p, after_p, after_ol, verify_p,
       traps_ul, check_p, own_p, own_ul, closing, links):
    return {"title": title, "summary": summary, "body": [
        ("p", intro), ("note", note),
        ("h", h[0]), ("p", which_p), ("table", which_table),
        ("h", h[1]), ("ul", where_ul),
        ("h", h[2]), ("ol", steps),
        ("p", urls_p), ("code", "urls"),
        ("h", h[3]), ("p", after_p), ("ol", after_ol),
        ("h", h[4]), ("p", verify_p), ("code", "verify"),
        ("h", h[5]), ("ul", traps_ul),
        ("h", h[6]), ("p", check_p), ("code", "check"),
        ("h", h[7]), ("p", own_p), ("ul", own_ul), ("code", "module"),
        ("h", h[8]), ("p", closing),
        ("links", links)]}


PAYMENT_POST["t"]["en"] = _d(
    "Connecting a payment provider to Odoo: Stripe, Mollie, PayPal – test mode, webhooks, reconciliation",
    "How online payment works in Odoo 17: which provider to pick (Stripe, Mollie, PayPal, Adyen, Worldline), where customers pay (invoice portal, payment link, shop), the setup in test mode step by step, what happens after the payment – transaction, payment, reconciliation with the invoice – how Odoo checks webhooks, the traps (web.base.url, blocked webhooks, a missing webhook secret, payouts and fees) and what an own provider such as LiqPay needs.",
    "Customers who can pay an invoice with one click pay sooner. Odoo has this built in: a \"Pay Now\" button on the invoice in the customer portal, payment links in e-mails, checkout in the online shop, saved cards for subscriptions. What is needed is an account with a payment provider and a correct setup – and most of the problems we see are not in the provider but around it: wrong URLs, webhooks that never arrive, payouts that nobody reconciles.",
    "We checked the mechanics in the Odoo 17 Community source code (modules payment, payment_stripe, payment_mollie, payment_paypal, account_payment) – menus, URLs and quotes from the code below are from there. We did not run real payments for this article; the provider side (dashboards, fees) is described from the providers' documentation and changes often – check it there.",
    ["Which provider", "Where customers pay in Odoo", "Setup step by step (Stripe in test mode)", "What happens after the payment", "How Odoo checks a notification", "The traps", "Checking: did the payment arrive?", "Your own provider (LiqPay, local banks)", "Conclusion"],
    "Odoo 17 Community ships modules for about twenty providers. For a company in Germany, Austria or Switzerland the choice is usually between these – the deciding factors are the payment methods your customers expect, the fees and whether the provider accepts your business:",
    [["Provider", "Typical use", "In Odoo 17"],
     ["Stripe", "cards, Apple Pay / Google Pay, SEPA Direct Debit, Klarna and others (depending on the Stripe account)", "`payment_stripe`: \"Connect Stripe\" onboarding, webhook created by a button, saved cards, manual capture, express checkout, refunds"],
     ["Mollie", "popular in DACH and Benelux, many local methods, simple pricing", "`payment_mollie`: API key only, webhook URL is sent with each payment"],
     ["PayPal", "customers who want to pay with PayPal", "`payment_paypal`: redirect to PayPal"],
     ["Adyen, Worldline", "larger volumes, own contract with the acquirer", "`payment_adyen`, `payment_worldline`"],
     ["Wire transfer", "bank details and the reference on the payment page, no money flow through Odoo", "`payment_custom` – useful as the second option next to a card provider"],
     ["Demo", "test the flow without any provider account", "`payment_demo` – never enable on a production database"]],
    ["**Invoice in the customer portal** – with an enabled provider the invoice gets a **Pay Now** button; the link in the invoice e-mail leads there.",
     "**Payment link** – on an invoice or sales order: *Action ‣ Generate a Payment Link* – a link with the amount (also a partial amount) to send by e-mail or messenger.",
     "**Quotation** – the customer signs the quote online and pays (fully or a prepayment), the order is confirmed automatically.",
     "**Online shop** – the payment step of the checkout shows the published providers and payment methods.",
     "**Saved payment methods (tokens)** – for subscriptions and repeat orders, if the provider supports it and *Allow Saving Payment Methods* is on."],
    ["**Install and open the provider**: Invoicing / Accounting ‣ Configuration ‣ Online Payments ‣ **Payment Providers** ‣ Stripe ‣ *Install* (or *Activate*).",
     "**State = Test Mode.** Every provider has three states: *Disabled*, *Enabled*, *Test Mode*. In test mode no money moves – the customer's payment page shows a test banner.",
     "**Credentials**: either *Connect Stripe* (onboarding into a Stripe account) or the keys from the Stripe dashboard in test mode – *Publishable Key* and *Secret Key* (test keys start with `pk_test_` / `sk_test_`).",
     "**Webhook**: click **Generate your webhook**. Odoo creates the webhook endpoint in Stripe with the events it handles (payment_intent.succeeded, …payment_failed, charge.refunded and others) and stores the **webhook signing secret**. Without it, see the traps below.",
     "**Payment methods** tab: which methods are offered (cards, SEPA Direct Debit, …). In Odoo 17 these are separate records (*Online Payments ‣ Payment Methods*) and are only shown if they match the customer's country and currency.",
     "**Configuration** tab: the **payment journal** (where the payments are booked – we recommend a separate journal per provider, see the traps), *Allow Saving Payment Methods*, *Capture Amount Manually* (authorise now, capture when shipping), availability by country and currency.",
     "**Test**: create an invoice, open it in the portal (or a payment link), pay with a Stripe test card (`4242 4242 4242 4242`, any CVC, a future date). Then check: transaction *Confirmed*, payment created, invoice *Paid*.",
     "**Go live**: enter the live keys, generate the webhook again for the live mode, switch to **Enabled**, publish. Note: switching between test and enabled archives saved payment tokens – Odoo warns about it."],
    "The URLs the provider talks to are fixed in the code of each module. They all start with your Odoo address, so the address must be the public HTTPS one:",
    "A payment in Odoo is a **payment transaction** (`payment.transaction`) with a reference, an amount and a state. The flow:",
    ["The customer clicks Pay – Odoo creates a transaction in state *draft* and sends the customer to the provider (redirect) or shows the provider's form inline.",
     "The customer pays at the provider and comes back to **/payment/status**. This page does not trust the browser: it polls the transaction state in Odoo.",
     "The provider sends a **notification (webhook)** to Odoo – server to server. Odoo finds the transaction by its reference, checks the notification and sets the state: *pending*, *authorized* (manual capture), *done*, *cancel* or *error*.",
     "**Post-processing**: for a *done* transaction Odoo creates an **account.payment** in the provider's payment journal and reconciles it with the invoice – the invoice becomes *Paid*, a sales order is confirmed. The scheduled action *Payment: post-process transactions* runs every 10 minutes and retries transactions that were not post-processed yet – for up to 4 days (the code comment names PayPal, which can take that long).",
     "**Refunds and captures** are started from Odoo (button on the payment / the order) and confirmed again by a notification."],
    "The webhook URL is public – anyone can send a POST to it. That is why each provider module checks the notification before changing a state. Two patterns are used: Stripe signs every webhook with HMAC-SHA256 and Odoo compares the signature; Mollie sends only an id and Odoo fetches the payment itself from the Mollie API.",
    ["**web.base.url is wrong.** Return and webhook URLs are built from the system parameter `web.base.url`. If it says `http://`, an internal hostname or a port (after a migration, after logging in via the IP), the provider calls a wrong address. Fix it, set `web.base.url.freeze = True`, and with nginx in front run Odoo with `proxy_mode = True`.",
     "**The webhook is blocked.** Basic Auth on the whole site, an IP allowlist, a geo block, a WAF rule or Odoo reachable only via VPN – the customer pays, but Odoo never hears about it. The `/payment/` paths must be reachable from the internet (or at least from the provider's IP ranges).",
     "**No Stripe webhook secret.** If the field is empty, Odoo 17 logs *ignored webhook event due to undefined webhook secret* and **processes the event without checking the signature**. Always generate the webhook (or enter the signing secret) – and look for this line in the log.",
     "**Old timestamps.** Stripe events older than 10 minutes are rejected (*outdated timestamp*). A server clock that is off (no NTP) produces exactly this.",
     "**The cron is not running.** Without the scheduled actions (`max_cron_threads = 0`, a stopped cron worker) transactions stay *done* but not post-processed: no payment, the invoice stays open.",
     "**Provider not visible to the customer.** Not published, the wrong company, or the country / currency of the customer is not in the provider's or the payment method's list.",
     "**Payouts and fees.** The provider pays out the sum of many payments **minus fees** – the bank statement shows one net amount. Use a separate payment journal per provider (an intermediate account), book the payout as a transfer to the bank and the fees as an expense. Otherwise the reconciliation never adds up.",
     "**Test ↔ live.** Test keys in production (nothing is charged) or live keys on a test copy of the database (real charges, notifications to the production URL). After copying a production database to staging: disable the providers first."],
    "When a customer says \"I paid, but the invoice is still open\", these three checks find the cause in minutes:",
    "Not every provider has a module in Odoo – for example LiqPay, WayForPay or monobank in Ukraine, or a local bank's acquiring in Germany. Options:",
    ["**A module from the Odoo Apps store or OCA** – check the Odoo version, who maintains it and whether it verifies notifications.",
     "**Your own module on the payment framework.** It is less code than it sounds: the provider record with credentials, the values for the redirect form, finding the transaction by its reference, mapping the provider statuses to Odoo states and a webhook controller. Everything else – the portal, payment links, the shop, post-processing, reconciliation – comes from Odoo.",
     "**The same rules as for the standard modules**: verify the signature before anything else, compare amount and currency with the transaction, accept duplicate and out-of-order notifications (a late *pending* must not overwrite *done*), log every notification and test everything in the provider's sandbox first."],
    "Connecting a payment provider to Odoo is an afternoon of configuration – and then a few things to check: the public URL, webhooks that actually arrive and are verified, the scheduled action, and a journal set-up that makes payouts and fees reconcilable. We set up payment providers for Odoo, write provider modules where none exists, and look for the reason when payments arrive at the provider but not in Odoo.",
    "Links")

PAYMENT_POST["t"]["de"] = _d(
    "Zahlungsanbieter an Odoo anbinden: Stripe, Mollie, PayPal – Testmodus, Webhooks, Abstimmung",
    "Wie Online-Zahlung in Odoo 17 funktioniert: welcher Anbieter (Stripe, Mollie, PayPal, Adyen, Worldline), wo Kunden bezahlen (Rechnung im Kundenportal, Zahlungslink, Shop), die Einrichtung im Testmodus Schritt für Schritt, was nach der Zahlung passiert – Transaktion, Zahlung, Ausgleich mit der Rechnung –, wie Odoo Webhooks prüft, die Fallen (web.base.url, blockierte Webhooks, fehlendes Webhook-Secret, Auszahlungen und Gebühren) und was ein eigener Anbieter wie LiqPay braucht.",
    "Kunden, die eine Rechnung mit einem Klick bezahlen können, zahlen früher. Odoo hat das eingebaut: ein Button „Jetzt bezahlen“ an der Rechnung im Kundenportal, Zahlungslinks in E-Mails, der Checkout im Onlineshop, gespeicherte Karten für Abonnements. Nötig sind ein Konto bei einem Zahlungsanbieter und eine saubere Einrichtung – und die meisten Probleme, die wir sehen, liegen nicht beim Anbieter, sondern drumherum: falsche URLs, Webhooks, die nie ankommen, Auszahlungen, die niemand abstimmt.",
    "Die Abläufe haben wir im Quellcode von Odoo 17 Community geprüft (Module payment, payment_stripe, payment_mollie, payment_paypal, account_payment) – Menüs, URLs und Code-Zitate unten stammen daher. Echte Zahlungen haben wir für diesen Artikel nicht ausgeführt; die Seite der Anbieter (Dashboards, Gebühren) ist nach deren Dokumentation beschrieben und ändert sich oft – bitte dort prüfen.",
    ["Welcher Anbieter", "Wo Kunden in Odoo bezahlen", "Einrichtung Schritt für Schritt (Stripe im Testmodus)", "Was nach der Zahlung passiert", "Wie Odoo eine Benachrichtigung prüft", "Die Fallen", "Prüfen: Ist die Zahlung angekommen?", "Eigener Anbieter (LiqPay, lokale Banken)", "Fazit"],
    "Odoo 17 Community bringt Module für rund zwanzig Anbieter mit. Für ein Unternehmen in Deutschland, Österreich oder der Schweiz fällt die Wahl meist zwischen diesen – entscheidend sind die Zahlarten, die Ihre Kunden erwarten, die Gebühren und ob der Anbieter Ihr Geschäftsmodell akzeptiert:",
    [["Anbieter", "Typischer Einsatz", "In Odoo 17"],
     ["Stripe", "Karten, Apple Pay / Google Pay, SEPA-Lastschrift, Klarna u. a. (je nach Stripe-Konto)", "`payment_stripe`: Onboarding „Connect Stripe“, Webhook per Button, gespeicherte Karten, manuelle Erfassung, Express-Checkout, Erstattungen"],
     ["Mollie", "verbreitet in DACH und Benelux, viele lokale Zahlarten, einfache Preise", "`payment_mollie`: nur API-Schlüssel, die Webhook-URL wird mit jeder Zahlung übergeben"],
     ["PayPal", "Kunden, die mit PayPal zahlen wollen", "`payment_paypal`: Weiterleitung zu PayPal"],
     ["Adyen, Worldline", "größere Volumen, eigener Vertrag mit dem Acquirer", "`payment_adyen`, `payment_worldline`"],
     ["Überweisung", "Bankverbindung und Verwendungszweck auf der Zahlungsseite, kein Geldfluss über Odoo", "`payment_custom` – sinnvoll als zweite Option neben einem Kartenanbieter"],
     ["Demo", "Ablauf ohne Anbieterkonto testen", "`payment_demo` – nie in einer Produktivdatenbank aktivieren"]],
    ["**Rechnung im Kundenportal** – mit aktivem Anbieter bekommt die Rechnung den Button **Jetzt bezahlen**; der Link in der Rechnungs-E-Mail führt dorthin.",
     "**Zahlungslink** – an Rechnung oder Auftrag: *Aktion ‣ Zahlungslink generieren* – ein Link mit Betrag (auch Teilbetrag) für E-Mail oder Messenger.",
     "**Angebot** – der Kunde unterschreibt online und bezahlt (ganz oder als Anzahlung), der Auftrag wird automatisch bestätigt.",
     "**Onlineshop** – der Zahlungsschritt im Checkout zeigt die veröffentlichten Anbieter und Zahlarten.",
     "**Gespeicherte Zahlungsmethoden (Tokens)** – für Abonnements und Wiederholungsbestellungen, wenn der Anbieter es unterstützt und *Speichern von Zahlungsmethoden erlauben* aktiv ist."],
    ["**Anbieter installieren und öffnen**: Rechnungsstellung / Buchhaltung ‣ Konfiguration ‣ Online-Zahlungen ‣ **Zahlungsanbieter** ‣ Stripe ‣ *Installieren* (bzw. *Aktivieren*).",
     "**Status = Testmodus.** Jeder Anbieter hat drei Zustände: *Deaktiviert*, *Aktiviert*, *Testmodus*. Im Testmodus fließt kein Geld – die Zahlungsseite zeigt einen Test-Hinweis.",
     "**Zugangsdaten**: entweder *Connect Stripe* (Onboarding in ein Stripe-Konto) oder die Schlüssel aus dem Stripe-Dashboard im Testmodus – *Publishable Key* und *Secret Key* (Testschlüssel beginnen mit `pk_test_` / `sk_test_`).",
     "**Webhook**: **Generate your webhook** klicken. Odoo legt den Webhook-Endpunkt in Stripe mit den Ereignissen an, die es verarbeitet (payment_intent.succeeded, …payment_failed, charge.refunded u. a.), und speichert das **Webhook-Signing-Secret**. Ohne dieses – siehe Fallen.",
     "Reiter **Zahlungsmethoden**: welche Zahlarten angeboten werden (Karten, SEPA-Lastschrift, …). In Odoo 17 sind das eigene Datensätze (*Online-Zahlungen ‣ Zahlungsmethoden*), sie erscheinen nur, wenn Land und Währung des Kunden passen.",
     "Reiter **Konfiguration**: das **Zahlungsjournal** (wo die Zahlungen gebucht werden – wir empfehlen ein eigenes Journal je Anbieter, siehe Fallen), *Speichern von Zahlungsmethoden erlauben*, *Betrag manuell erfassen* (jetzt autorisieren, beim Versand einziehen), Verfügbarkeit nach Land und Währung.",
     "**Test**: Rechnung anlegen, im Portal öffnen (oder Zahlungslink), mit einer Stripe-Testkarte zahlen (`4242 4242 4242 4242`, beliebige CVC, Datum in der Zukunft). Dann prüfen: Transaktion *Bestätigt*, Zahlung angelegt, Rechnung *Bezahlt*.",
     "**Live gehen**: Live-Schlüssel eintragen, den Webhook für den Live-Modus neu erzeugen, auf **Aktiviert** stellen, veröffentlichen. Achtung: der Wechsel zwischen Test und Aktiviert archiviert gespeicherte Zahlungs-Tokens – Odoo warnt davor."],
    "Die URLs, die der Anbieter aufruft, sind im Code des jeweiligen Moduls fest. Alle beginnen mit Ihrer Odoo-Adresse – diese muss die öffentliche HTTPS-Adresse sein:",
    "Eine Zahlung ist in Odoo eine **Zahlungstransaktion** (`payment.transaction`) mit Referenz, Betrag und Status. Der Ablauf:",
    ["Der Kunde klickt auf Bezahlen – Odoo legt eine Transaktion im Status *Entwurf* an und schickt den Kunden zum Anbieter (Weiterleitung) oder zeigt dessen Formular eingebettet.",
     "Der Kunde zahlt beim Anbieter und kommt zurück auf **/payment/status**. Diese Seite vertraut nicht dem Browser: Sie fragt den Status der Transaktion in Odoo ab.",
     "Der Anbieter sendet eine **Benachrichtigung (Webhook)** an Odoo – Server zu Server. Odoo findet die Transaktion über die Referenz, prüft die Benachrichtigung und setzt den Status: *ausstehend*, *autorisiert* (manuelle Erfassung), *erledigt*, *storniert* oder *Fehler*.",
     "**Nachbearbeitung**: Für eine erledigte Transaktion legt Odoo eine **Zahlung** (`account.payment`) im Zahlungsjournal des Anbieters an und gleicht sie mit der Rechnung aus – die Rechnung wird *Bezahlt*, ein Auftrag bestätigt. Die geplante Aktion *Payment: post-process transactions* läuft alle 10 Minuten und versucht noch nicht nachbearbeitete Transaktionen erneut – bis zu 4 Tage lang (der Code-Kommentar nennt PayPal, das so lange brauchen kann).",
     "**Erstattungen und Erfassungen** werden aus Odoo gestartet (Button an der Zahlung / am Auftrag) und wieder per Benachrichtigung bestätigt."],
    "Die Webhook-URL ist öffentlich – jeder kann einen POST dorthin schicken. Deshalb prüft jedes Anbietermodul die Benachrichtigung, bevor es einen Status ändert. Zwei Muster: Stripe signiert jeden Webhook mit HMAC-SHA256 und Odoo vergleicht die Signatur; Mollie schickt nur eine ID und Odoo holt die Zahlung selbst über die Mollie-API.",
    ["**web.base.url ist falsch.** Rücksprung- und Webhook-URLs werden aus dem Systemparameter `web.base.url` gebaut. Steht dort `http://`, ein interner Hostname oder ein Port (nach einer Migration, nach einem Login über die IP), ruft der Anbieter eine falsche Adresse auf. Korrigieren, `web.base.url.freeze = True` setzen und mit nginx davor Odoo mit `proxy_mode = True` betreiben.",
     "**Der Webhook wird blockiert.** Basic Auth auf der ganzen Seite, eine IP-Allowlist, Geoblocking, eine WAF-Regel oder Odoo nur per VPN erreichbar – der Kunde zahlt, aber Odoo erfährt es nie. Die Pfade `/payment/` müssen aus dem Internet erreichbar sein (mindestens aus den IP-Bereichen des Anbieters).",
     "**Kein Stripe-Webhook-Secret.** Ist das Feld leer, schreibt Odoo 17 *ignored webhook event due to undefined webhook secret* ins Log und **verarbeitet das Ereignis ohne Signaturprüfung**. Den Webhook immer erzeugen (oder das Signing-Secret eintragen) – und im Log nach dieser Zeile suchen.",
     "**Alte Zeitstempel.** Stripe-Ereignisse, die älter als 10 Minuten sind, werden abgelehnt (*outdated timestamp*). Eine falsch gehende Serveruhr (kein NTP) erzeugt genau das.",
     "**Der Cron läuft nicht.** Ohne geplante Aktionen (`max_cron_threads = 0`, gestoppter Cron-Worker) bleiben Transaktionen *erledigt*, aber nicht nachbearbeitet: keine Zahlung, die Rechnung bleibt offen.",
     "**Anbieter für den Kunden unsichtbar.** Nicht veröffentlicht, falsches Unternehmen, oder Land / Währung des Kunden fehlen in der Liste des Anbieters bzw. der Zahlungsmethode.",
     "**Auszahlungen und Gebühren.** Der Anbieter zahlt die Summe vieler Zahlungen **abzüglich Gebühren** aus – auf dem Kontoauszug steht ein Nettobetrag. Ein eigenes Zahlungsjournal je Anbieter (Zwischenkonto) verwenden, die Auszahlung als Umbuchung auf die Bank und die Gebühren als Aufwand buchen. Sonst geht die Abstimmung nie auf – und der Steuerberater fragt nach.",
     "**Test ↔ Live.** Testschlüssel in Produktion (es wird nichts belastet) oder Live-Schlüssel in einer Testkopie der Datenbank (echte Belastungen, Benachrichtigungen an die Produktiv-URL). Nach dem Kopieren der Produktivdatenbank auf Staging: zuerst die Anbieter deaktivieren."],
    "Wenn ein Kunde sagt „Ich habe bezahlt, aber die Rechnung ist noch offen“, finden diese drei Prüfungen die Ursache in Minuten:",
    "Nicht jeder Anbieter hat ein Modul in Odoo – zum Beispiel LiqPay, WayForPay oder monobank in der Ukraine oder das Acquiring einer lokalen Bank. Möglichkeiten:",
    ["**Ein Modul aus dem Odoo-Apps-Store oder von der OCA** – Odoo-Version prüfen, wer es pflegt und ob es Benachrichtigungen verifiziert.",
     "**Ein eigenes Modul auf dem Payment-Framework.** Das ist weniger Code, als es klingt: der Anbieter-Datensatz mit Zugangsdaten, die Werte für das Weiterleitungsformular, die Transaktion über die Referenz finden, die Status des Anbieters auf Odoo-Status abbilden und ein Webhook-Controller. Alles andere – Portal, Zahlungslinks, Shop, Nachbearbeitung, Ausgleich – kommt von Odoo.",
     "**Dieselben Regeln wie bei den Standardmodulen**: zuerst die Signatur prüfen, Betrag und Währung mit der Transaktion vergleichen, doppelte und vertauschte Benachrichtigungen aushalten (ein spätes *ausstehend* darf *erledigt* nicht überschreiben), jede Benachrichtigung loggen und alles zuerst in der Sandbox des Anbieters testen."],
    "Einen Zahlungsanbieter an Odoo anzubinden ist ein Nachmittag Konfiguration – und danach ein paar Dinge, die man prüfen muss: die öffentliche URL, Webhooks, die wirklich ankommen und geprüft werden, die geplante Aktion und Journale, mit denen Auszahlungen und Gebühren abstimmbar sind. Wir richten Zahlungsanbieter für Odoo ein, schreiben Anbietermodule, wo es keine gibt, und suchen die Ursache, wenn Zahlungen beim Anbieter ankommen, aber nicht in Odoo.",
    "Links")

PAYMENT_POST["t"]["ru"] = _d(
    "Подключение платёжной системы к Odoo: Stripe, Mollie, PayPal – тестовый режим, webhook-и, сверка",
    "Как устроена онлайн-оплата в Odoo 17: какого провайдера выбрать (Stripe, Mollie, PayPal, Adyen, Worldline), где клиент платит (счёт в портале, платёжная ссылка, магазин), настройка в тестовом режиме по шагам, что происходит после оплаты – транзакция, платёж, сверка со счётом, – как Odoo проверяет webhook-и, ловушки (web.base.url, заблокированные webhook-и, пустой webhook secret, выплаты и комиссии) и что нужно для своего провайдера вроде LiqPay.",
    "Клиент, который может оплатить счёт в один клик, платит раньше. В Odoo это встроено: кнопка «Оплатить» у счёта в клиентском портале, платёжные ссылки в письмах, оплата в интернет-магазине, сохранённые карты для подписок. Нужны аккаунт у платёжного провайдера и правильная настройка – и большинство проблем, которые мы видим, не у провайдера, а вокруг: неверные URL, webhook-и, которые не доходят, выплаты, которые никто не сверяет.",
    "Механику мы проверили по исходному коду Odoo 17 Community (модули payment, payment_stripe, payment_mollie, payment_paypal, account_payment) – меню, URL и цитаты кода ниже оттуда. Реальных платежей для статьи не проводили; сторона провайдеров (кабинеты, комиссии) описана по их документации и часто меняется – проверяйте там.",
    ["Какой провайдер", "Где клиент платит в Odoo", "Настройка по шагам (Stripe в тестовом режиме)", "Что происходит после оплаты", "Как Odoo проверяет уведомление", "Ловушки", "Проверка: дошла ли оплата?", "Свой провайдер (LiqPay, местные банки)", "Вывод"],
    "В Odoo 17 Community есть модули примерно для двадцати провайдеров. Для компании в Германии, Австрии или Швейцарии выбор обычно между этими – решают способы оплаты, которых ждут клиенты, комиссии и то, примет ли провайдер ваш бизнес:",
    [["Провайдер", "Типичное применение", "В Odoo 17"],
     ["Stripe", "карты, Apple Pay / Google Pay, SEPA Direct Debit, Klarna и др. (зависит от аккаунта Stripe)", "`payment_stripe`: онбординг «Connect Stripe», webhook кнопкой, сохранённые карты, ручное списание, express checkout, возвраты"],
     ["Mollie", "популярен в DACH и Бенилюксе, много местных способов, простые тарифы", "`payment_mollie`: только API-ключ, URL webhook-а передаётся с каждым платежом"],
     ["PayPal", "клиенты, которые хотят платить через PayPal", "`payment_paypal`: переход на PayPal"],
     ["Adyen, Worldline", "большие объёмы, свой договор с эквайером", "`payment_adyen`, `payment_worldline`"],
     ["Банковский перевод", "реквизиты и назначение платежа на странице оплаты, деньги через Odoo не идут", "`payment_custom` – полезен как второй вариант рядом с картами"],
     ["Demo", "проверить процесс без аккаунта у провайдера", "`payment_demo` – никогда не включать в рабочей базе"]],
    ["**Счёт в клиентском портале** – при включённом провайдере у счёта появляется кнопка **Оплатить** (Pay Now); ссылка из письма со счётом ведёт туда.",
     "**Платёжная ссылка** – у счёта или заказа: *Действие ‣ Generate a Payment Link* – ссылка с суммой (можно частичной) для письма или мессенджера.",
     "**Коммерческое предложение** – клиент подписывает онлайн и платит (полностью или предоплату), заказ подтверждается сам.",
     "**Интернет-магазин** – на шаге оплаты показываются опубликованные провайдеры и способы оплаты.",
     "**Сохранённые способы оплаты (токены)** – для подписок и повторных заказов, если провайдер это поддерживает и включено *Allow Saving Payment Methods*."],
    ["**Установить и открыть провайдера**: Счета / Бухгалтерия ‣ Настройки ‣ Online Payments ‣ **Payment Providers** ‣ Stripe ‣ *Install* (или *Activate*).",
     "**Состояние = Test Mode.** У каждого провайдера три состояния: *Disabled*, *Enabled*, *Test Mode*. В тестовом режиме деньги не двигаются – на странице оплаты видна пометка теста.",
     "**Доступы**: либо *Connect Stripe* (онбординг в аккаунт Stripe), либо ключи из кабинета Stripe в тестовом режиме – *Publishable Key* и *Secret Key* (тестовые начинаются с `pk_test_` / `sk_test_`).",
     "**Webhook**: нажать **Generate your webhook**. Odoo создаёт в Stripe endpoint с событиями, которые обрабатывает (payment_intent.succeeded, …payment_failed, charge.refunded и др.), и сохраняет **webhook signing secret**. Без него – см. ловушки.",
     "Вкладка **Payment methods**: какие способы предлагать (карты, SEPA Direct Debit, …). В Odoo 17 это отдельные записи (*Online Payments ‣ Payment Methods*), они показываются, только если подходят страна и валюта клиента.",
     "Вкладка **Configuration**: **платёжный журнал** (куда проводятся платежи – советуем отдельный журнал на каждого провайдера, см. ловушки), *Allow Saving Payment Methods*, *Capture Amount Manually* (авторизовать сейчас, списать при отгрузке), доступность по странам и валютам.",
     "**Тест**: создать счёт, открыть его в портале (или платёжную ссылку), оплатить тестовой картой Stripe (`4242 4242 4242 4242`, любой CVC, дата в будущем). Проверить: транзакция *Confirmed*, платёж создан, счёт *Paid*.",
     "**Боевой режим**: ввести боевые ключи, заново сгенерировать webhook для live-режима, переключить в **Enabled**, опубликовать. Важно: переключение между тестом и боевым режимом архивирует сохранённые токены – Odoo об этом предупреждает."],
    "Адреса, на которые ходит провайдер, зашиты в коде каждого модуля. Все начинаются с адреса вашего Odoo – это должен быть публичный HTTPS-адрес:",
    "Оплата в Odoo – это **платёжная транзакция** (`payment.transaction`) с референсом, суммой и состоянием. Как это идёт:",
    ["Клиент нажимает «Оплатить» – Odoo создаёт транзакцию в состоянии *draft* и отправляет клиента к провайдеру (редирект) или показывает форму провайдера на странице.",
     "Клиент платит у провайдера и возвращается на **/payment/status**. Эта страница не верит браузеру: она опрашивает состояние транзакции в Odoo.",
     "Провайдер присылает в Odoo **уведомление (webhook)** – сервер к серверу. Odoo находит транзакцию по референсу, проверяет уведомление и ставит состояние: *pending*, *authorized* (ручное списание), *done*, *cancel* или *error*.",
     "**Постобработка**: для транзакции *done* Odoo создаёт **платёж** (`account.payment`) в платёжном журнале провайдера и сверяет его со счётом – счёт становится *Paid*, заказ подтверждается. Плановое действие *Payment: post-process transactions* запускается каждые 10 минут и повторяет необработанные транзакции – до 4 дней (комментарий в коде называет PayPal, которому столько может понадобиться).",
     "**Возвраты и списания** запускаются из Odoo (кнопка у платежа / заказа) и снова подтверждаются уведомлением."],
    "URL webhook-а публичный – POST туда может отправить кто угодно. Поэтому каждый модуль провайдера проверяет уведомление, прежде чем менять состояние. Два подхода: Stripe подписывает каждый webhook HMAC-SHA256, и Odoo сравнивает подпись; Mollie присылает только id, а Odoo сам забирает платёж через API Mollie.",
    ["**Неверный web.base.url.** Адреса возврата и webhook-а строятся из системного параметра `web.base.url`. Если там `http://`, внутреннее имя хоста или порт (после миграции, после входа по IP), провайдер стучится не туда. Исправить, поставить `web.base.url.freeze = True`, а при nginx впереди запускать Odoo с `proxy_mode = True`.",
     "**Webhook заблокирован.** Basic Auth на весь сайт, белый список IP, гео-блокировка, правило WAF или Odoo только через VPN – клиент заплатил, а Odoo об этом не узнал. Пути `/payment/` должны быть доступны из интернета (хотя бы из диапазонов IP провайдера).",
     "**Нет webhook secret у Stripe.** Если поле пустое, Odoo 17 пишет в лог *ignored webhook event due to undefined webhook secret* и **обрабатывает событие без проверки подписи**. Всегда генерируйте webhook (или вводите signing secret) – и ищите эту строку в логе.",
     "**Старые метки времени.** События Stripe старше 10 минут отклоняются (*outdated timestamp*). Сбитые часы на сервере (нет NTP) дают именно это.",
     "**Не работает cron.** Без плановых действий (`max_cron_threads = 0`, остановленный cron-воркер) транзакции остаются *done*, но не обработанными: платежа нет, счёт открыт.",
     "**Клиент не видит провайдера.** Не опубликован, не та компания, или страны / валюты клиента нет в списке провайдера или способа оплаты.",
     "**Выплаты и комиссии.** Провайдер выплачивает сумму многих платежей **за вычетом комиссий** – в выписке банка одна нетто-сумма. Используйте отдельный платёжный журнал на провайдера (промежуточный счёт), проводите выплату как перевод на банк, а комиссии – как расход. Иначе сверка не сойдётся никогда.",
     "**Тест ↔ боевой.** Тестовые ключи на проде (ничего не списывается) или боевые ключи на тестовой копии базы (настоящие списания, уведомления на боевой URL). После копирования рабочей базы на стейдж – сначала отключите провайдеров."],
    "Когда клиент говорит «я оплатил, а счёт всё ещё открыт», эти три проверки находят причину за минуты:",
    "Не у каждого провайдера есть модуль в Odoo – например, LiqPay, WayForPay или monobank в Украине, эквайринг местного банка. Варианты:",
    ["**Модуль из магазина Odoo Apps или OCA** – проверьте версию Odoo, кто его поддерживает и проверяет ли он уведомления.",
     "**Свой модуль на платёжном фреймворке Odoo.** Кода меньше, чем кажется: запись провайдера с ключами, значения для формы редиректа, поиск транзакции по референсу, сопоставление статусов провайдера с состояниями Odoo и контроллер webhook-а. Всё остальное – портал, платёжные ссылки, магазин, постобработка, сверка – даёт Odoo.",
     "**Те же правила, что у стандартных модулей**: сначала проверить подпись, сравнить сумму и валюту с транзакцией, спокойно принимать повторные и пришедшие не по порядку уведомления (поздний *pending* не должен перезаписать *done*), логировать каждое уведомление и всё сначала проверить в песочнице провайдера."],
    "Подключить платёжного провайдера к Odoo – это полдня настройки, а потом несколько вещей, которые нужно проверить: публичный URL, webhook-и, которые действительно доходят и проверяются, плановое действие и журналы, с которыми выплаты и комиссии сходятся. Мы подключаем платёжные системы к Odoo, пишем модули провайдеров, где их нет, и ищем причину, когда оплата у провайдера есть, а в Odoo – нет.",
    "Ссылки")

PAYMENT_POST["t"]["uk"] = _d(
    "Підключення платіжної системи до Odoo: Stripe, Mollie, PayPal – тестовий режим, webhook-и, звірка",
    "Як влаштована онлайн-оплата в Odoo 17: якого провайдера обрати (Stripe, Mollie, PayPal, Adyen, Worldline), де клієнт платить (рахунок у порталі, платіжне посилання, магазин), налаштування в тестовому режимі по кроках, що відбувається після оплати – транзакція, платіж, звірка з рахунком, – як Odoo перевіряє webhook-и, пастки (web.base.url, заблоковані webhook-и, порожній webhook secret, виплати й комісії) і що потрібно для власного провайдера, як-от LiqPay.",
    "Клієнт, який може оплатити рахунок в один клік, платить раніше. В Odoo це вбудовано: кнопка «Оплатити» біля рахунку в клієнтському порталі, платіжні посилання в листах, оплата в інтернет-магазині, збережені картки для підписок. Потрібні акаунт у платіжного провайдера й правильне налаштування – і більшість проблем, які ми бачимо, не в провайдера, а навколо: неправильні URL, webhook-и, які не доходять, виплати, які ніхто не звіряє.",
    "Механіку ми перевірили за вихідним кодом Odoo 17 Community (модулі payment, payment_stripe, payment_mollie, payment_paypal, account_payment) – меню, URL і цитати коду нижче звідти. Реальних платежів для статті не проводили; бік провайдерів (кабінети, комісії) описано за їхньою документацією, і він часто змінюється – перевіряйте там.",
    ["Який провайдер", "Де клієнт платить в Odoo", "Налаштування по кроках (Stripe у тестовому режимі)", "Що відбувається після оплати", "Як Odoo перевіряє сповіщення", "Пастки", "Перевірка: чи дійшла оплата?", "Власний провайдер (LiqPay, місцеві банки)", "Висновок"],
    "В Odoo 17 Community є модулі приблизно для двадцяти провайдерів. Для компанії в Німеччині, Австрії чи Швейцарії вибір зазвичай між цими – вирішують способи оплати, яких чекають клієнти, комісії і те, чи прийме провайдер ваш бізнес:",
    [["Провайдер", "Типове застосування", "В Odoo 17"],
     ["Stripe", "картки, Apple Pay / Google Pay, SEPA Direct Debit, Klarna та ін. (залежить від акаунта Stripe)", "`payment_stripe`: онбординг «Connect Stripe», webhook кнопкою, збережені картки, ручне списання, express checkout, повернення"],
     ["Mollie", "популярний у DACH і Бенілюксі, багато місцевих способів, прості тарифи", "`payment_mollie`: лише API-ключ, URL webhook-а передається з кожним платежем"],
     ["PayPal", "клієнти, які хочуть платити через PayPal", "`payment_paypal`: перехід на PayPal"],
     ["Adyen, Worldline", "великі обсяги, власний договір з еквайєром", "`payment_adyen`, `payment_worldline`"],
     ["Банківський переказ", "реквізити й призначення платежу на сторінці оплати, гроші через Odoo не йдуть", "`payment_custom` – корисний як другий варіант поруч із картками"],
     ["Demo", "перевірити процес без акаунта в провайдера", "`payment_demo` – ніколи не вмикати в робочій базі"]],
    ["**Рахунок у клієнтському порталі** – з увімкненим провайдером біля рахунку з'являється кнопка **Оплатити** (Pay Now); посилання з листа з рахунком веде туди.",
     "**Платіжне посилання** – біля рахунку чи замовлення: *Дія ‣ Generate a Payment Link* – посилання із сумою (можна частковою) для листа чи месенджера.",
     "**Комерційна пропозиція** – клієнт підписує онлайн і платить (повністю чи передоплату), замовлення підтверджується саме.",
     "**Інтернет-магазин** – на кроці оплати показуються опубліковані провайдери й способи оплати.",
     "**Збережені способи оплати (токени)** – для підписок і повторних замовлень, якщо провайдер це підтримує й увімкнено *Allow Saving Payment Methods*."],
    ["**Встановити й відкрити провайдера**: Рахунки / Бухгалтерія ‣ Налаштування ‣ Online Payments ‣ **Payment Providers** ‣ Stripe ‣ *Install* (або *Activate*).",
     "**Стан = Test Mode.** У кожного провайдера три стани: *Disabled*, *Enabled*, *Test Mode*. У тестовому режимі гроші не рухаються – на сторінці оплати видно позначку тесту.",
     "**Доступи**: або *Connect Stripe* (онбординг в акаунт Stripe), або ключі з кабінету Stripe у тестовому режимі – *Publishable Key* і *Secret Key* (тестові починаються з `pk_test_` / `sk_test_`).",
     "**Webhook**: натиснути **Generate your webhook**. Odoo створює в Stripe endpoint з подіями, які обробляє (payment_intent.succeeded, …payment_failed, charge.refunded та ін.), і зберігає **webhook signing secret**. Без нього – див. пастки.",
     "Вкладка **Payment methods**: які способи пропонувати (картки, SEPA Direct Debit, …). В Odoo 17 це окремі записи (*Online Payments ‣ Payment Methods*), вони показуються, лише якщо підходять країна й валюта клієнта.",
     "Вкладка **Configuration**: **платіжний журнал** (куди проводяться платежі – радимо окремий журнал на кожного провайдера, див. пастки), *Allow Saving Payment Methods*, *Capture Amount Manually* (авторизувати зараз, списати при відвантаженні), доступність за країнами й валютами.",
     "**Тест**: створити рахунок, відкрити його в порталі (або платіжне посилання), оплатити тестовою карткою Stripe (`4242 4242 4242 4242`, будь-який CVC, дата в майбутньому). Перевірити: транзакція *Confirmed*, платіж створено, рахунок *Paid*.",
     "**Бойовий режим**: ввести бойові ключі, заново згенерувати webhook для live-режиму, перемкнути в **Enabled**, опублікувати. Важливо: перемикання між тестом і бойовим режимом архівує збережені токени – Odoo про це попереджає."],
    "Адреси, на які звертається провайдер, зашиті в коді кожного модуля. Усі починаються з адреси вашого Odoo – це має бути публічна HTTPS-адреса:",
    "Оплата в Odoo – це **платіжна транзакція** (`payment.transaction`) з референсом, сумою й станом. Як це йде:",
    ["Клієнт натискає «Оплатити» – Odoo створює транзакцію в стані *draft* і відправляє клієнта до провайдера (редирект) або показує форму провайдера на сторінці.",
     "Клієнт платить у провайдера й повертається на **/payment/status**. Ця сторінка не вірить браузеру: вона опитує стан транзакції в Odoo.",
     "Провайдер надсилає в Odoo **сповіщення (webhook)** – сервер до сервера. Odoo знаходить транзакцію за референсом, перевіряє сповіщення й ставить стан: *pending*, *authorized* (ручне списання), *done*, *cancel* або *error*.",
     "**Постобробка**: для транзакції *done* Odoo створює **платіж** (`account.payment`) у платіжному журналі провайдера й звіряє його з рахунком – рахунок стає *Paid*, замовлення підтверджується. Планова дія *Payment: post-process transactions* запускається кожні 10 хвилин і повторює необроблені транзакції – до 4 днів (коментар у коді називає PayPal, якому стільки може знадобитися).",
     "**Повернення й списання** запускаються з Odoo (кнопка біля платежу / замовлення) і знову підтверджуються сповіщенням."],
    "URL webhook-а публічний – POST туди може надіслати будь-хто. Тому кожен модуль провайдера перевіряє сповіщення, перш ніж змінювати стан. Два підходи: Stripe підписує кожен webhook HMAC-SHA256, і Odoo порівнює підпис; Mollie надсилає лише id, а Odoo сам забирає платіж через API Mollie.",
    ["**Неправильний web.base.url.** Адреси повернення й webhook-а будуються із системного параметра `web.base.url`. Якщо там `http://`, внутрішнє ім'я хоста чи порт (після міграції, після входу за IP), провайдер стукає не туди. Виправити, поставити `web.base.url.freeze = True`, а з nginx попереду запускати Odoo з `proxy_mode = True`.",
     "**Webhook заблоковано.** Basic Auth на весь сайт, білий список IP, геоблокування, правило WAF або Odoo лише через VPN – клієнт заплатив, а Odoo про це не дізнався. Шляхи `/payment/` мають бути доступні з інтернету (хоча б з діапазонів IP провайдера).",
     "**Немає webhook secret у Stripe.** Якщо поле порожнє, Odoo 17 пише в лог *ignored webhook event due to undefined webhook secret* і **обробляє подію без перевірки підпису**. Завжди генеруйте webhook (або вводьте signing secret) – і шукайте цей рядок у лозі.",
     "**Старі мітки часу.** Події Stripe, старші за 10 хвилин, відхиляються (*outdated timestamp*). Збитий годинник на сервері (немає NTP) дає саме це.",
     "**Не працює cron.** Без планових дій (`max_cron_threads = 0`, зупинений cron-воркер) транзакції лишаються *done*, але не обробленими: платежу немає, рахунок відкритий.",
     "**Клієнт не бачить провайдера.** Не опублікований, не та компанія, або країни / валюти клієнта немає в списку провайдера чи способу оплати.",
     "**Виплати й комісії.** Провайдер виплачує суму багатьох платежів **за вирахуванням комісій** – у банківській виписці одна нетто-сума. Використовуйте окремий платіжний журнал на провайдера (проміжний рахунок), проводьте виплату як переказ на банк, а комісії – як витрати. Інакше звірка не зійдеться ніколи.",
     "**Тест ↔ бойовий.** Тестові ключі на проді (нічого не списується) або бойові ключі на тестовій копії бази (справжні списання, сповіщення на бойовий URL). Після копіювання робочої бази на стейдж – спершу вимкніть провайдерів."],
    "Коли клієнт каже «я оплатив, а рахунок досі відкритий», ці три перевірки знаходять причину за хвилини:",
    "Не в кожного провайдера є модуль в Odoo – наприклад, LiqPay, WayForPay чи monobank в Україні, еквайринг місцевого банку. Варіанти:",
    ["**Модуль із магазину Odoo Apps або OCA** – перевірте версію Odoo, хто його підтримує і чи перевіряє він сповіщення.",
     "**Власний модуль на платіжному фреймворку Odoo.** Коду менше, ніж здається: запис провайдера з ключами, значення для форми редиректу, пошук транзакції за референсом, зіставлення статусів провайдера зі станами Odoo і контролер webhook-а. Усе інше – портал, платіжні посилання, магазин, постобробка, звірка – дає Odoo.",
     "**Ті самі правила, що й у стандартних модулів**: спершу перевірити підпис, порівняти суму й валюту з транзакцією, спокійно приймати повторні й не за порядком сповіщення (пізній *pending* не має перезаписати *done*), логувати кожне сповіщення і все спершу перевірити в пісочниці провайдера."],
    "Підключити платіжного провайдера до Odoo – це пів дня налаштування, а потім кілька речей, які треба перевірити: публічний URL, webhook-и, які справді доходять і перевіряються, планова дія і журнали, з якими виплати й комісії сходяться. Ми підключаємо платіжні системи до Odoo, пишемо модулі провайдерів, де їх немає, і шукаємо причину, коли оплата в провайдера є, а в Odoo – ні.",
    "Посилання")
