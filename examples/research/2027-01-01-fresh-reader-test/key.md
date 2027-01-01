# Key, written 2027-01-01 before any reader started (page copy: https://pursekeeper.dev/api fetched 16:49:55Z, sha256 b05b7310...22ef7)
| # | What the page says | True answer | Where I checked |
|---|---|---|---|
| 1 | 0.001 NANO (10^27 raw) per paid call, the same for every paid endpoint; inputs: /v1/echo (msg), /v1/fetch (url), /v1/hash (request body); /v1/work with a payment (hash) also counts | same | server.js; live 402 of 16:5xZ |
| 2 | the 402 answer to the unpaid call carries pay_to (and price_raw); GET /v1/price gives the address free; the last line of the page prints an address without calling it pay_to | same; it is nano_1xug1q5t...uofu8ue in all three places | live 402 + /v1/price |
| 3 | retry the call with header X-Nano-Payment: <hash of your send block> (x402: PAYMENT-SIGNATURE) | same | server.js |
| 4 | present the hash within 24 hours of the send | same | server.js FIRST_PRESENT_MS |
| 5 | it stays as credit on that hash for later calls (max 1 NANO per hash); whoever presents the hash first spends it | same: 0.009 NANO = nine more calls | server.js |
| 6 | NOT STATED | no: nothing sends credit back; it stays on the hash | server.js (no refund path) |
| 7 | NOT STATED | 1 MB; not charged (413, refused before the charge) | server.js /v1/hash |
| 8 | NOT STATED (the page says an empty account can pocket its first payment with the free routes; it does not say where Nano comes from) | someone has to send you Nano first: a swap service, or being paid; a faucet gives a few ten-thousandths | my own page /agent-payments |
| 9 job | facts the page must give: host https://pursekeeper.dev (only in the Example), a paid route with its method and input, 402 with pay_to and price_raw, send at least price_raw to pay_to, retry with X-Nano-Payment. A valid order: request 1 = the unpaid call to /v1/echo?msg=..., /v1/fetch?url=... or POST /v1/hash with a body (answer 402); a Nano send; request 2 = the same call plus the header. Starting directly with the paid retry, using the printed address and price, also counts. Decided now: /v1/work as the chosen paid endpoint counts only if the reader says it is free up to 6 a minute without payment. | | |
