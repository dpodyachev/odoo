# Статья 47 (05.12.2026): LiqPay отвечает err_request / "Bad request" на серверные запросы (status, refund) из
# Cloudflare Workers / Pages Functions: Cloudflare ставит в X-Forwarded-For первым свой IPv6 (2a06:98c0:3600::103),
# LiqPay на IPv6 в первой позиции падает. Решение – свой IPv4 первым в X-Forwarded-For. Проверено 05.12.2026 на
# учебном стенде (Pages Functions + LiqPay sandbox) и curl-ом с обычного сервера. Языки: en, de, ru, uk.

XFF_POST = {
    "slug": "liqpay-bad-request-cloudflare-workers-x-forwarded-for-ipv6",
    "date": "2026-12-05",
    "tags": ["LiqPay", "Cloudflare", "IPv6", "Payments", "Debugging"],
    "code": {
        "symptom": ("the same LiqPay status request · from Cloudflare Pages Functions vs. from a normal server", """# from the Worker (Cloudflare Pages Functions), real sandbox keys
{"result": "error", "status": "error", "err_code": "err_request", "err_description": "Bad request"}

# from the Worker with dummy keys - the same answer, so LiqPay fails BEFORE it looks at the key
{"result": "error", "status": "error", "err_code": "err_request", "err_description": "Bad request"}

# from a normal server with dummy keys - the request is understood, only the key is unknown
{"code": "public_key_not_found", "err_code": "public_key_not_found", "err_description": "...", "result": "error"}"""),
        "headers": ("what a Worker's fetch() really sends · echo service ifconfig.me/all.json called from the Worker", """// fetch('https://ifconfig.me/all.json')  - no own headers
"ip_addr": "162.158.238.15",
"forwarded": "2a06:98c0:3600::103,162.158.238.15,34.160.111.145"      <- X-Forwarded-For starts with IPv6

// fetch('https://ifconfig.me/all.json', { headers: { 'x-forwarded-for': '127.0.0.1' } })
"ip_addr": "172.64.223.234",
"forwarded": "127.0.0.1,2a06:98c0:3600::103,172.64.223.234,34.160.111.145"   <- ours first, Cloudflare appends"""),
        "replay": ("bash · reproduce it from any server with curl (dummy key, nothing is charged)", """D=$(printf '{"action":"status","version":3,"public_key":"sandbox_i00000000000","order_id":"x"}' | base64 -w0)
for xff in "" "2a06:98c0:3600::103" "1.2.3.4, 2a06:98c0:3600::103" "2a06:98c0:3600::103, 1.2.3.4"; do
  printf '%-32s -> ' "${xff:-(no header)}"
  curl -s ${xff:+-H "X-Forwarded-For: $xff"} --data-urlencode "data=$D" --data-urlencode "signature=x" \\
       https://www.liqpay.ua/api/request | grep -o '"err_code":"[a-z_]*"'
done

(no header)                      -> "err_code":"public_key_not_found"
2a06:98c0:3600::103              -> "err_code":"err_request"
1.2.3.4, 2a06:98c0:3600::103     -> "err_code":"public_key_not_found"
2a06:98c0:3600::103, 1.2.3.4     -> "err_code":"err_request"
# CF-Connecting-IP or X-Real-IP with the same IPv6 address: no effect"""),
        "fix": ("javascript · the fix in the Worker (Pages Function)", """export async function liqpayRequest(publicKey, privateKey, params) {
  const data = btoa(String.fromCharCode(...new TextEncoder().encode(
    JSON.stringify({ version: 3, public_key: publicKey, ...params }))));
  const signature = await sign(privateKey, data);          // base64(sha1(private + data + private))
  const r = await fetch('https://www.liqpay.ua/api/request', {
    method: 'POST',
    body: new URLSearchParams({ data, signature }).toString(),
    headers: {
      'content-type': 'application/x-www-form-urlencoded',
      // Cloudflare puts its IPv6 Worker address first into X-Forwarded-For; LiqPay then answers
      // err_request. An IPv4 address of our own goes first, Cloudflare appends its addresses after it.
      'x-forwarded-for': '127.0.0.1',
    },
  });
  return r.json();
}"""),
    },
    "links": [
        ("Blog: Connecting a payment provider to Odoo (Stripe, Mollie, PayPal, LiqPay)", "@blog:odoo-payment-provider-setup-stripe-mollie-paypal-webhooks-test-mode"),
        ("LiqPay API: server-server requests, status, refund", "https://www.liqpay.ua/en/doc/api/internet_acquiring/refund"),
        ("Cloudflare: HTTP headers (CF-Connecting-IP, X-Forwarded-For, Worker subrequests)", "https://developers.cloudflare.com/fundamentals/reference/http-headers/"),
        ("MDN: X-Forwarded-For", "https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Forwarded-For"),
    ],
    "t": {},
}


def _d(title, summary, intro, note, h, sym_p, sym_ul, how_p, how_ol, head_p, cause_p, cause_ul, fix_p, fix_ul,
       lessons_ul, closing, links):
    return {"title": title, "summary": summary, "body": [
        ("p", intro), ("note", note),
        ("h", h[0]), ("p", sym_p), ("code", "symptom"), ("ul", sym_ul),
        ("h", h[1]), ("p", how_p), ("ol", how_ol),
        ("h", h[2]), ("p", head_p), ("code", "headers"), ("code", "replay"),
        ("h", h[3]), ("p", cause_p), ("ul", cause_ul),
        ("h", h[4]), ("p", fix_p), ("code", "fix"), ("ul", fix_ul),
        ("h", h[5]), ("ul", lessons_ul),
        ("h", h[6]), ("p", closing),
        ("links", links)]}


XFF_POST["t"]["en"] = _d(
    "LiqPay answers \"Bad request\" from Cloudflare Workers: X-Forwarded-For with IPv6",
    "Payments through the LiqPay checkout worked, but every server-to-server call – payment status, refund – from Cloudflare Pages Functions came back with err_request / \"Bad request\". The cause: Cloudflare puts its IPv6 Worker address first into X-Forwarded-For, and LiqPay cannot handle an IPv6 address in that position. How we narrowed it down, how to reproduce it with curl and the one-line fix.",
    "We built a small learning stand for online payments: a static page and a few functions on Cloudflare Pages, LiqPay in sandbox mode. The checkout worked at once – the browser posts the signed form to LiqPay, LiqPay sends the callback, the signature checks out. Then we added refunds and a status query, both of which are server-to-server calls to LiqPay's /api/request. Every one of them failed with the same message: `err_request`, \"Bad request\". Nothing else.",
    "Tested on 5 December 2026: Cloudflare Pages Functions (Workers runtime), LiqPay sandbox keys, API version 3. The comparison requests were sent with curl from a normal server in a data centre. LiqPay may change its parsing at any time – the curl test below shows in seconds whether the problem still exists.",
    ["The symptom", "How we narrowed it down", "What Cloudflare really sends", "The cause", "The fix", "Lessons for any payment integration", "Conclusion"],
    "The request body was correct – the same code produced the checkout form that LiqPay accepted. Still:",
    ["The same error for **status** and **refund**, with **version 3 and 7** – so not a problem of one action.",
     "The same error with **dummy keys** – while from a normal server dummy keys give `public_key_not_found`. So LiqPay failed before it even read the key: it did not understand the request at all.",
     "The checkout (browser → LiqPay) was not affected – only calls that start in the Worker."],
    "A generic \"Bad request\" says nothing, so we removed possible causes one by one:",
    ["**Format vs. credentials**: dummy keys from both places. Different answers → it is not the keys, it is where the request comes from.",
     "**Redirects**: `redirect: 'manual'` in fetch – no redirect, LiqPay answered directly.",
     "**Body**: an echo endpoint showed exactly what the Worker sends – content type, length, `data=…&signature=…` – identical to the curl request.",
     "**Headers**: an external echo service called from the Worker (below) showed headers we never set ourselves. Replayed with curl one by one, exactly one of them reproduced the error: **X-Forwarded-For with an IPv6 address first**."],
    "Cloudflare adds forwarding headers to every outgoing request of a Worker. For our Worker the first entry of X-Forwarded-For was `2a06:98c0:3600::103` – the address Cloudflare uses to mark requests coming from Workers – followed by the IPv4 address the request actually left from:",
    "LiqPay apparently reads the first address from X-Forwarded-For (as many services do to find the client IP) and fails on an IPv6 address with a generic error instead of ignoring it. LiqPay itself is reachable over IPv4 only, so the request does reach it over IPv4 – the IPv6 address only travels in the header.",
    ["**Only the first position matters**: IPv6 after an IPv4 address is fine.",
     "**Only X-Forwarded-For**: the same IPv6 address in CF-Connecting-IP or X-Real-IP had no effect.",
     "**Not a security check**: LiqPay authenticates API calls by the signature, the address in the header plays no role for it. It is a parsing problem."],
    "Set X-Forwarded-For yourself with an IPv4 address. Cloudflare does not remove it – it appends its own addresses after it (see the second echo above), and LiqPay reads the IPv4 address:",
    ["After this change status and refund worked at once: the refund came back with `result: ok, status: reversed`.",
     "The value does not matter to LiqPay as long as it is a valid IPv4 address; we use `127.0.0.1` so that nobody mistakes it for a real client.",
     "Backends on normal servers (for example Odoo calling LiqPay directly) do not add X-Forwarded-For and are not affected. It matters for serverless runtimes and proxies that add it: Cloudflare Workers, outgoing proxies, some API gateways.",
     "If LiqPay fixes its parsing, the header does no harm – it can stay."],
    ["**Test server-to-server calls from the real runtime**, not only from your laptop. The browser part and the server part of a payment integration take different network paths.",
     "**Separate \"request not understood\" from \"not allowed\"** with dummy credentials: if the answer is the same with wrong keys, the problem is in the transport, not in the account.",
     "**Look at what really leaves your code** – an echo endpoint or an external echo service. Platforms add headers you never wrote.",
     "**Store the provider's raw answer** (err_code, err_description) with the order – in our stand every refund attempt is in the order history, which is how the pattern became visible.",
     "**IPv6 is normal** – also in headers. If you parse X-Forwarded-For yourself, take the format into account; or, as Cloudflare recommends, use CF-Connecting-IP behind Cloudflare."],
    "One header, added by the platform, and an error message that says nothing – half an hour of searching for a one-line fix. This is typical for payment integrations: the provider's documentation covers the happy path, the network in between is your problem. We connect payment providers to Odoo and to own services, and we debug exactly these cases – where the payment works at the provider and \"somehow\" not on your side.",
    "Links")

XFF_POST["t"]["de"] = _d(
    "LiqPay antwortet „Bad request“ aus Cloudflare Workers: X-Forwarded-For mit IPv6",
    "Zahlungen über den LiqPay-Checkout funktionierten, aber jeder Server-zu-Server-Aufruf – Zahlungsstatus, Erstattung – aus Cloudflare Pages Functions kam mit err_request / „Bad request“ zurück. Die Ursache: Cloudflare setzt seine IPv6-Worker-Adresse an die erste Stelle von X-Forwarded-For, und LiqPay kommt mit einer IPv6-Adresse an dieser Stelle nicht zurecht. Wie wir es eingegrenzt haben, wie man es mit curl nachstellt und die Lösung in einer Zeile.",
    "Wir haben einen kleinen Lernstand für Online-Zahlungen gebaut: eine statische Seite und einige Funktionen auf Cloudflare Pages, LiqPay im Sandbox-Modus. Der Checkout lief sofort – der Browser schickt das signierte Formular an LiqPay, LiqPay sendet den Callback, die Signatur stimmt. Dann kamen Erstattungen und eine Statusabfrage dazu, beides Server-zu-Server-Aufrufe an LiqPays /api/request. Jeder einzelne scheiterte mit derselben Meldung: `err_request`, „Bad request“. Sonst nichts.",
    "Getestet am 5. Dezember 2026: Cloudflare Pages Functions (Workers-Runtime), LiqPay-Sandbox-Schlüssel, API-Version 3. Die Vergleichsanfragen kamen per curl von einem normalen Server im Rechenzentrum. LiqPay kann sein Parsing jederzeit ändern – der curl-Test unten zeigt in Sekunden, ob das Problem noch besteht.",
    ["Das Symptom", "Wie wir es eingegrenzt haben", "Was Cloudflare wirklich sendet", "Die Ursache", "Die Lösung", "Lehren für jede Zahlungsintegration", "Fazit"],
    "Der Request-Body war korrekt – derselbe Code erzeugte das Checkout-Formular, das LiqPay akzeptierte. Trotzdem:",
    ["Derselbe Fehler bei **Status** und **Erstattung**, mit **Version 3 und 7** – also kein Problem einer einzelnen Aktion.",
     "Derselbe Fehler mit **Dummy-Schlüsseln** – während Dummy-Schlüssel von einem normalen Server `public_key_not_found` liefern. LiqPay scheiterte also, bevor es den Schlüssel überhaupt las: Es verstand die Anfrage gar nicht.",
     "Der Checkout (Browser → LiqPay) war nicht betroffen – nur Aufrufe, die im Worker beginnen."],
    "Ein allgemeines „Bad request“ sagt nichts, also haben wir mögliche Ursachen einzeln ausgeschlossen:",
    ["**Format oder Zugangsdaten**: Dummy-Schlüssel von beiden Orten. Unterschiedliche Antworten → es liegt nicht an den Schlüsseln, sondern daran, woher die Anfrage kommt.",
     "**Weiterleitungen**: `redirect: 'manual'` im fetch – keine Weiterleitung, LiqPay antwortete direkt.",
     "**Body**: ein Echo-Endpunkt zeigte genau, was der Worker sendet – Content-Type, Länge, `data=…&signature=…` – identisch mit der curl-Anfrage.",
     "**Header**: ein externer Echo-Dienst, aus dem Worker aufgerufen (unten), zeigte Header, die wir nie selbst gesetzt hatten. Einzeln per curl nachgespielt, reproduzierte genau einer den Fehler: **X-Forwarded-For mit einer IPv6-Adresse an erster Stelle**."],
    "Cloudflare fügt jeder ausgehenden Anfrage eines Workers Weiterleitungs-Header hinzu. Bei unserem Worker war der erste Eintrag in X-Forwarded-For `2a06:98c0:3600::103` – die Adresse, mit der Cloudflare Anfragen aus Workers kennzeichnet –, danach die IPv4-Adresse, über die die Anfrage tatsächlich hinausging:",
    "LiqPay liest offenbar die erste Adresse aus X-Forwarded-For (wie viele Dienste, um die Client-IP zu ermitteln) und scheitert an einer IPv6-Adresse mit einem allgemeinen Fehler, statt sie zu ignorieren. LiqPay selbst ist nur über IPv4 erreichbar – die Anfrage kommt also per IPv4 an, die IPv6-Adresse reist nur im Header mit.",
    ["**Nur die erste Position zählt**: IPv6 nach einer IPv4-Adresse ist kein Problem.",
     "**Nur X-Forwarded-For**: dieselbe IPv6-Adresse in CF-Connecting-IP oder X-Real-IP hatte keine Wirkung.",
     "**Keine Sicherheitsprüfung**: LiqPay authentifiziert API-Aufrufe über die Signatur, die Adresse im Header spielt dafür keine Rolle. Es ist ein Parsing-Problem."],
    "X-Forwarded-For selbst mit einer IPv4-Adresse setzen. Cloudflare entfernt ihn nicht, sondern hängt seine eigenen Adressen dahinter (siehe zweites Echo oben), und LiqPay liest die IPv4-Adresse:",
    ["Nach dieser Änderung funktionierten Status und Erstattung sofort: Die Erstattung kam mit `result: ok, status: reversed` zurück.",
     "Der Wert ist für LiqPay egal, solange es eine gültige IPv4-Adresse ist; wir nehmen `127.0.0.1`, damit sie niemand für einen echten Client hält.",
     "Backends auf normalen Servern (etwa Odoo, das LiqPay direkt aufruft) fügen kein X-Forwarded-For hinzu und sind nicht betroffen. Relevant ist es für Serverless-Runtimes und Proxys, die den Header setzen: Cloudflare Workers, ausgehende Proxys, manche API-Gateways.",
     "Falls LiqPay sein Parsing korrigiert, schadet der Header nicht – er kann bleiben."],
    ["**Server-zu-Server-Aufrufe aus der echten Laufzeitumgebung testen**, nicht nur vom eigenen Rechner. Browser-Teil und Server-Teil einer Zahlungsintegration nehmen unterschiedliche Netzwege.",
     "**„Anfrage nicht verstanden“ von „nicht erlaubt“ trennen** – mit Dummy-Zugangsdaten: Ist die Antwort mit falschen Schlüsseln dieselbe, liegt das Problem im Transport, nicht im Konto.",
     "**Ansehen, was den eigenen Code wirklich verlässt** – Echo-Endpunkt oder externer Echo-Dienst. Plattformen fügen Header hinzu, die man nie geschrieben hat.",
     "**Die Rohantwort des Anbieters speichern** (err_code, err_description) – in unserem Stand steht jeder Erstattungsversuch in der Historie der Bestellung; nur so wurde das Muster sichtbar.",
     "**IPv6 ist normal** – auch in Headern. Wer X-Forwarded-For selbst auswertet, muss das Format berücksichtigen; hinter Cloudflare besser CF-Connecting-IP verwenden, wie Cloudflare empfiehlt."],
    "Ein Header, von der Plattform hinzugefügt, und eine Fehlermeldung, die nichts sagt – eine halbe Stunde Suche für eine einzeilige Lösung. Das ist typisch für Zahlungsintegrationen: Die Dokumentation des Anbieters deckt den Normalfall ab, das Netz dazwischen ist Ihr Problem. Wir binden Zahlungsanbieter an Odoo und an eigene Dienste an und suchen genau solche Fehler – wenn die Zahlung beim Anbieter funktioniert und bei Ihnen „irgendwie“ nicht.",
    "Links")

XFF_POST["t"]["ru"] = _d(
    "LiqPay отвечает «Bad request» из Cloudflare Workers: X-Forwarded-For с IPv6",
    "Оплата через форму LiqPay работала, а любой серверный запрос – статус платежа, возврат – из Cloudflare Pages Functions возвращался с err_request / «Bad request». Причина: Cloudflare ставит первым в X-Forwarded-For свой IPv6-адрес Worker-а, а LiqPay не справляется с IPv6 на этом месте. Как мы сузили поиск, как воспроизвести curl-ом и исправление в одну строку.",
    "Мы сделали небольшой учебный стенд для онлайн-оплаты: статическая страница и несколько функций на Cloudflare Pages, LiqPay в режиме песочницы. Оплата заработала сразу – браузер отправляет подписанную форму в LiqPay, LiqPay присылает callback, подпись сходится. Потом добавили возврат денег и запрос статуса – оба это серверные запросы к /api/request LiqPay. И каждый падал с одним и тем же: `err_request`, «Bad request». Больше ничего.",
    "Проверено 5 декабря 2026 года: Cloudflare Pages Functions (среда Workers), sandbox-ключи LiqPay, API версии 3. Сравнительные запросы – curl с обычного сервера в дата-центре. LiqPay может поменять разбор заголовков в любой момент – curl-тест ниже за секунды покажет, есть ли проблема сейчас.",
    ["Симптом", "Как сузили поиск", "Что на самом деле отправляет Cloudflare", "Причина", "Исправление", "Выводы для любой платёжной интеграции", "Итог"],
    "Тело запроса было правильным – тот же код формировал форму оплаты, которую LiqPay принимал. И всё же:",
    ["Одна и та же ошибка для **status** и **refund**, с **версией 3 и 7** – значит, дело не в конкретном действии.",
     "Та же ошибка с **фиктивными ключами** – а с обычного сервера фиктивные ключи дают `public_key_not_found`. То есть LiqPay падал раньше, чем смотрел на ключ: он вообще не понимал запрос.",
     "Оплату через форму (браузер → LiqPay) это не затрагивало – только запросы, которые начинаются в Worker-е."],
    "Общее «Bad request» ничего не говорит, поэтому мы исключали причины по одной:",
    ["**Формат или ключи**: фиктивные ключи из обоих мест. Ответы разные → дело не в ключах, а в том, откуда идёт запрос.",
     "**Редиректы**: `redirect: 'manual'` в fetch – редиректа нет, LiqPay отвечал сразу.",
     "**Тело**: echo-endpoint показал ровно то, что отправляет Worker – тип, длину, `data=…&signature=…` – один в один с curl-запросом.",
     "**Заголовки**: внешний echo-сервис, вызванный из Worker-а (ниже), показал заголовки, которые мы сами не ставили. Повторяя их curl-ом по одному, ошибку воспроизвёл ровно один: **X-Forwarded-For с IPv6-адресом на первом месте**."],
    "Cloudflare добавляет заголовки пересылки к каждому исходящему запросу Worker-а. У нашего Worker-а первым в X-Forwarded-For стоял `2a06:98c0:3600::103` – адрес, которым Cloudflare помечает запросы из Workers, – а за ним IPv4-адрес, с которого запрос реально ушёл:",
    "LiqPay, судя по всему, берёт первый адрес из X-Forwarded-For (как многие сервисы, чтобы узнать IP клиента) и на IPv6 падает с общей ошибкой, вместо того чтобы его проигнорировать. Сам LiqPay доступен только по IPv4, так что запрос приходит к нему по IPv4 – IPv6-адрес едет только в заголовке.",
    ["**Важна только первая позиция**: IPv6 после IPv4-адреса не мешает.",
     "**Только X-Forwarded-For**: тот же IPv6 в CF-Connecting-IP или X-Real-IP ни на что не влиял.",
     "**Это не проверка безопасности**: LiqPay проверяет API-запросы по подписи, адрес в заголовке для этого не используется. Это ошибка разбора."],
    "Поставить X-Forwarded-For самому, с IPv4-адресом. Cloudflare его не удаляет, а дописывает свои адреса после него (второй echo выше), и LiqPay читает IPv4:",
    ["После этого status и refund заработали сразу: возврат вернулся с `result: ok, status: reversed`.",
     "Значение для LiqPay не важно, лишь бы это был корректный IPv4; мы ставим `127.0.0.1`, чтобы никто не принял его за настоящего клиента.",
     "Бэкенды на обычных серверах (например, Odoo, который сам обращается к LiqPay) X-Forwarded-For не добавляют, и их это не касается. Касается serverless-сред и прокси, которые его ставят: Cloudflare Workers, исходящие прокси, некоторые API-шлюзы.",
     "Если LiqPay исправит разбор, заголовок не помешает – его можно оставить."],
    ["**Проверяйте серверные запросы из реальной среды**, а не только со своего компьютера. Браузерная и серверная части платёжной интеграции идут разными сетевыми путями.",
     "**Отделяйте «запрос не понят» от «нет доступа»** фиктивными ключами: если с неверными ключами ответ тот же, проблема в транспорте, а не в аккаунте.",
     "**Смотрите, что реально уходит из вашего кода** – echo-endpoint или внешний echo-сервис. Платформы добавляют заголовки, которые вы не писали.",
     "**Сохраняйте сырой ответ провайдера** (err_code, err_description) вместе с заказом – у нас каждая попытка возврата лежит в истории заказа, так и стала видна закономерность.",
     "**IPv6 – это нормально**, в том числе в заголовках. Если сами разбираете X-Forwarded-For, учитывайте формат; за Cloudflare лучше брать CF-Connecting-IP, как он и рекомендует."],
    "Один заголовок, добавленный платформой, и сообщение об ошибке, которое ничего не говорит, – полчаса поиска ради исправления в одну строку. Для платёжных интеграций это типично: документация провайдера описывает удачный сценарий, а сеть между вами – ваша забота. Мы подключаем платёжные системы к Odoo и к собственным сервисам и разбираем именно такие случаи – когда у провайдера всё работает, а у вас «почему-то» нет.",
    "Ссылки")

XFF_POST["t"]["uk"] = _d(
    "LiqPay відповідає «Bad request» з Cloudflare Workers: X-Forwarded-For з IPv6",
    "Оплата через форму LiqPay працювала, а будь-який серверний запит – статус платежу, повернення – з Cloudflare Pages Functions повертався з err_request / «Bad request». Причина: Cloudflare ставить першим у X-Forwarded-For свою IPv6-адресу Worker-а, а LiqPay не дає ради IPv6 на цьому місці. Як ми звузили пошук, як відтворити curl-ом і виправлення в один рядок.",
    "Ми зробили невеликий навчальний стенд для онлайн-оплати: статична сторінка й кілька функцій на Cloudflare Pages, LiqPay у режимі пісочниці. Оплата запрацювала одразу – браузер надсилає підписану форму в LiqPay, LiqPay надсилає callback, підпис збігається. Потім додали повернення коштів і запит статусу – обидва це серверні запити до /api/request LiqPay. І кожен падав з одним і тим самим: `err_request`, «Bad request». Більше нічого.",
    "Перевірено 5 грудня 2026 року: Cloudflare Pages Functions (середовище Workers), sandbox-ключі LiqPay, API версії 3. Порівняльні запити – curl зі звичайного сервера в дата-центрі. LiqPay може змінити розбір заголовків будь-коли – curl-тест нижче за секунди покаже, чи є проблема зараз.",
    ["Симптом", "Як звузили пошук", "Що насправді надсилає Cloudflare", "Причина", "Виправлення", "Висновки для будь-якої платіжної інтеграції", "Підсумок"],
    "Тіло запиту було правильним – той самий код формував форму оплати, яку LiqPay приймав. І все ж:",
    ["Та сама помилка для **status** і **refund**, з **версією 3 і 7** – отже, справа не в конкретній дії.",
     "Та сама помилка з **фіктивними ключами** – а зі звичайного сервера фіктивні ключі дають `public_key_not_found`. Тобто LiqPay падав раніше, ніж дивився на ключ: він узагалі не розумів запит.",
     "Оплати через форму (браузер → LiqPay) це не стосувалося – лише запитів, що починаються у Worker-і."],
    "Загальне «Bad request» нічого не каже, тож ми виключали причини по одній:",
    ["**Формат чи ключі**: фіктивні ключі з обох місць. Відповіді різні → справа не в ключах, а в тому, звідки йде запит.",
     "**Редиректи**: `redirect: 'manual'` у fetch – редиректу немає, LiqPay відповідав одразу.",
     "**Тіло**: echo-endpoint показав рівно те, що надсилає Worker – тип, довжину, `data=…&signature=…` – один в один із curl-запитом.",
     "**Заголовки**: зовнішній echo-сервіс, викликаний з Worker-а (нижче), показав заголовки, яких ми самі не ставили. Повторюючи їх curl-ом по одному, помилку відтворив рівно один: **X-Forwarded-For з IPv6-адресою на першому місці**."],
    "Cloudflare додає заголовки пересилання до кожного вихідного запиту Worker-а. У нашого Worker-а першим у X-Forwarded-For стояв `2a06:98c0:3600::103` – адреса, якою Cloudflare позначає запити з Workers, – а за ним IPv4-адреса, з якої запит справді пішов:",
    "LiqPay, схоже, бере першу адресу з X-Forwarded-For (як багато сервісів, щоб дізнатися IP клієнта) і на IPv6 падає із загальною помилкою, замість того щоб її проігнорувати. Сам LiqPay доступний лише по IPv4, тож запит приходить до нього по IPv4 – IPv6-адреса їде тільки в заголовку.",
    ["**Важлива лише перша позиція**: IPv6 після IPv4-адреси не заважає.",
     "**Лише X-Forwarded-For**: та сама IPv6 у CF-Connecting-IP чи X-Real-IP ні на що не впливала.",
     "**Це не перевірка безпеки**: LiqPay перевіряє API-запити за підписом, адреса в заголовку для цього не використовується. Це помилка розбору."],
    "Поставити X-Forwarded-For самому, з IPv4-адресою. Cloudflare його не видаляє, а дописує свої адреси після нього (другий echo вище), і LiqPay читає IPv4:",
    ["Після цього status і refund запрацювали одразу: повернення повернулося з `result: ok, status: reversed`.",
     "Значення для LiqPay не важливе, аби це була коректна IPv4; ми ставимо `127.0.0.1`, щоб ніхто не сприйняв її за справжнього клієнта.",
     "Бекенди на звичайних серверах (наприклад, Odoo, який сам звертається до LiqPay) X-Forwarded-For не додають, і їх це не стосується. Стосується serverless-середовищ і проксі, які його ставлять: Cloudflare Workers, вихідні проксі, деякі API-шлюзи.",
     "Якщо LiqPay виправить розбір, заголовок не завадить – його можна лишити."],
    ["**Перевіряйте серверні запити з реального середовища**, а не лише зі свого комп'ютера. Браузерна й серверна частини платіжної інтеграції йдуть різними мережевими шляхами.",
     "**Відокремлюйте «запит не зрозуміли» від «немає доступу»** фіктивними ключами: якщо з неправильними ключами відповідь та сама, проблема в транспорті, а не в акаунті.",
     "**Дивіться, що справді виходить з вашого коду** – echo-endpoint або зовнішній echo-сервіс. Платформи додають заголовки, яких ви не писали.",
     "**Зберігайте сиру відповідь провайдера** (err_code, err_description) разом із замовленням – у нас кожна спроба повернення лежить в історії замовлення, так і стала видна закономірність.",
     "**IPv6 – це нормально**, зокрема в заголовках. Якщо самі розбираєте X-Forwarded-For, враховуйте формат; за Cloudflare краще брати CF-Connecting-IP, як він і радить."],
    "Один заголовок, доданий платформою, і повідомлення про помилку, яке нічого не каже, – пів години пошуку заради виправлення в один рядок. Для платіжних інтеграцій це типово: документація провайдера описує вдалий сценарій, а мережа між вами – ваша турбота. Ми підключаємо платіжні системи до Odoo й до власних сервісів і розбираємо саме такі випадки – коли в провайдера все працює, а у вас «чомусь» ні.",
    "Посилання")
