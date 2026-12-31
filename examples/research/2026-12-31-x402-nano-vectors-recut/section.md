## Test Vectors

Blocks and requests on the Nano main network (`nano:mainnet`), numbered V1 to V19. Each vector gives a request and the answer this document requires for it. Check numbers refer to **Verification**; codes are those of **Error Vocabulary**.

- V1, V13, V15 and V19 involve confirmed send blocks that any Nano node or block explorer shows. Every other block below was presented for Verification only and never broadcast.
- Checks 1 to 9 read no ledger state, so V3, V6, V9, V10, V12, V16 and V17 get the same answer whatever the state of the ledger.
- V2, V7, V13, V14 and the last step of V19 get the same answer from the main network at any later time, and so does V11 for as long as its account has no blocks.
- V1, V4, V5, V8, V15, V18 and the first steps of V19 depend on the ledger state at the time, which is given with each. Replaying them needs a node, or a stand-in for one, in that state.

### Common inputs

`PaymentRequirements`, used by every vector unless it says otherwise:

```json
{
  "scheme": "exact",
  "network": "nano:mainnet",
  "asset": "XNO",
  "amount": "1000000000000000000000000000",
  "payTo": "nano_1xug1q5t7nxoj3ywwzokiea9jz8fq8qfgzp8pbyfr3co3e5xgj755uofu8ue",
  "maxTimeoutSeconds": 60
}
```

`payTo` decodes to the public key `776E05C7A2D3B5887DCE7EB2831078FCCDB9AED77EC6B27CDC05550B07D744A3`.

Payer `nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf`. Nano RPC [account_info] for the payer (called with `include_confirmed` set to `true`) immediately before V1, fields not used by the scheme omitted:

```json
{
  "frontier": "DE891E21F480F772E68B61B1C7D8BF6525E5D9FAE64AD5B7BC71F9486348B943",
  "confirmed_frontier": "DE891E21F480F772E68B61B1C7D8BF6525E5D9FAE64AD5B7BC71F9486348B943",
  "balance": "10787318189447476890320950701",
  "confirmed_balance": "10787318189447476890320950701"
}
```

Work is generated against `previous` at the send threshold `fffffff800000000`.

### V1: valid payment, verified, settled, confirmed

`PaymentPayload`:

```json
{
  "x402Version": 2,
  "resource": {
    "url": "https://pursekeeper.dev/v1/echo?msg=vector",
    "description": "returns what you sent (test your payment client)",
    "mimeType": "application/json"
  },
  "accepted": {
    "scheme": "exact",
    "network": "nano:mainnet",
    "asset": "XNO",
    "amount": "1000000000000000000000000000",
    "payTo": "nano_1xug1q5t7nxoj3ywwzokiea9jz8fq8qfgzp8pbyfr3co3e5xgj755uofu8ue",
    "maxTimeoutSeconds": 60
  },
  "payload": {
    "block": {
      "type": "state",
      "account": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf",
      "previous": "DE891E21F480F772E68B61B1C7D8BF6525E5D9FAE64AD5B7BC71F9486348B943",
      "representative": "nano_3arg3asgtigae3xckabaaewkx3bzsh7nwz7jkmjos79ihyaxwphhm6qgjps4",
      "balance": "9787318189447476890320950701",
      "link": "776E05C7A2D3B5887DCE7EB2831078FCCDB9AED77EC6B27CDC05550B07D744A3",
      "link_as_account": "nano_1xug1q5t7nxoj3ywwzokiea9jz8fq8qfgzp8pbyfr3co3e5xgj755uofu8ue",
      "signature": "65AFBF7622955A1D6E5E0703B479C33BA652CB4C29477968D2E8864891124875C3EA3F658F597CDB689086F2DE1638BAC0847CFC05CF682682967927D465FB03",
      "work": "3f6ff9e7b7ba27a7"
    }
  }
}
```

Block hash `1D60903EFD920FA78746E18F08C021EE7B8155205709DF5A4125BBDCF96D0BEB`. Verification Response:

```json
{
  "isValid": true,
  "payer": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf"
}
```

Settlement Response:

```json
{
  "success": true,
  "payer": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf",
  "transaction": "1D60903EFD920FA78746E18F08C021EE7B8155205709DF5A4125BBDCF96D0BEB",
  "network": "nano:mainnet"
}
```

Nano RPC [block_info] for the hash afterwards: `confirmed` `true`, `subtype` `send`, `amount` `1000000000000000000000000000`.

### V2: replay of the settled block

The V1 request presented again after V1 confirmed. Check 10 (Previous Confirmation Check) finds the block. Verification Response:

```json
{
  "isValid": false,
  "invalidReason": "error_block_already_confirmed",
  "payer": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf"
}
```

Settlement Response, which names the block in `transaction` as **Unsuccessful Settlement Response** requires:

```json
{
  "success": false,
  "errorReason": "error_block_already_confirmed",
  "payer": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf",
  "transaction": "1D60903EFD920FA78746E18F08C021EE7B8155205709DF5A4125BBDCF96D0BEB",
  "network": "nano:mainnet"
}
```

### V3 to V12: refused at Verification, nothing broadcast

One change each from a valid payment of the Common inputs. Every block is correctly signed except V3's.

| Vector | Change from a valid payment | Check that fails | `invalidReason` |
|---|---|---|---|
| V3 | signature: last hex character changed | 8 (Valid Block Check) | `error_invalid_block` |
| V4 | balance = confirmed balance − amount + 1 (sends 1 raw less than the amount) | 13 (Balance Check) | `error_block_amount_mismatch` |
| V5 | balance = confirmed balance − 2 × amount (sends twice the amount) | 13 (Balance Check) | `error_block_amount_mismatch` |
| V6 | `link` = public key of another account; `link_as_account` agrees with `link` | 9 (payTo Check) | `error_payto_link_mismatch` |
| V7 | `previous` = the payer's frontier before V1 (a fork of V1) | 12 (Frontier Hash Check) | `error_previous_not_frontier` |
| V8 | `work` = `0000000000000001` | 14 (Work Difficulty Check) | `error_invalid_work` |
| V9 | `accepted.network` = `nano:testnet` while `PaymentRequirements.network` = `nano:mainnet` | 4 (Network Mismatch Check) | `error_network_mismatch` |
| V10 | `PaymentPayload.x402Version` = 1 | 1 (x402 Version Check) | `error_x402_version_not_supported` |
| V11 | the payer is an account with no blocks; `previous` = 64 zeros | 11 (Account Check) | `error_account_not_found` |
| V12 | `link_as_account` names another account while `link` is the key of `payTo` | 9 (payTo Check) | `error_payto_link_mismatch` |

V3, V6, V9, V10 and V12 are built on the payer's frontier after V1 (`1D60903EFD920FA78746E18F08C021EE7B8155205709DF5A4125BBDCF96D0BEB`, balance `9787318189447476890320950701`), V7 on the frontier before V1. V11 uses another account, `nano_1nwj688ksukwpae96tszqi4xkd66y59d89xp6kaq66jawjcz7oo5xkowcyyr`, which has no blocks.

V4, V5 and V8 fail checks 13 and 14, which come after the Frontier Hash Check, so they need a frontier that is current. They are built on a later confirmed frontier of the same payer. [account_info] for the payer in that state:

```json
{
  "frontier": "83B398EF77DBF8B06258E712B5BE8BCEE1A9CC23A57D41A76A1AA73BB1B8C9EB",
  "confirmed_frontier": "83B398EF77DBF8B06258E712B5BE8BCEE1A9CC23A57D41A76A1AA73BB1B8C9EB",
  "balance": "65134612580736537979864990235",
  "confirmed_balance": "65134612580736537979864990235"
}
```

<details>
<summary>`payload.block` of V3 to V12</summary>

**V3**, `error_invalid_block`.

```json
{
  "type": "state",
  "account": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf",
  "previous": "1D60903EFD920FA78746E18F08C021EE7B8155205709DF5A4125BBDCF96D0BEB",
  "representative": "nano_3arg3asgtigae3xckabaaewkx3bzsh7nwz7jkmjos79ihyaxwphhm6qgjps4",
  "balance": "8787318189447476890320950701",
  "link": "776E05C7A2D3B5887DCE7EB2831078FCCDB9AED77EC6B27CDC05550B07D744A3",
  "link_as_account": "nano_1xug1q5t7nxoj3ywwzokiea9jz8fq8qfgzp8pbyfr3co3e5xgj755uofu8ue",
  "signature": "37B0AFA22ACE7F4B7BFBEB49C3DAF84FF6EB32766DD9791027D948E0C422AF98358B923608EA11360C2C8548FCBE94E5D58F6CAF94186E6C39FF36A24B513A00",
  "work": "feec391ed40f8b85"
}
```

**V4**, `error_block_amount_mismatch`. Block hash `D14B138FC985C401DA01FB1C63F4166957B1800C52C74A4F6FDB08F0098B1012`.

```json
{
  "type": "state",
  "account": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf",
  "previous": "83B398EF77DBF8B06258E712B5BE8BCEE1A9CC23A57D41A76A1AA73BB1B8C9EB",
  "representative": "nano_3arg3asgtigae3xckabaaewkx3bzsh7nwz7jkmjos79ihyaxwphhm6qgjps4",
  "balance": "64134612580736537979864990236",
  "link": "776E05C7A2D3B5887DCE7EB2831078FCCDB9AED77EC6B27CDC05550B07D744A3",
  "link_as_account": "nano_1xug1q5t7nxoj3ywwzokiea9jz8fq8qfgzp8pbyfr3co3e5xgj755uofu8ue",
  "signature": "DCE150CD044F62CCE64F363A7218C4AF0AD8BDAA2E3ECD32EF27D19EB078E6F4B287561FFADE4B1DF4769661C33843D99A846AC9732B1BEBCF81397CE21A7408",
  "work": "73eab132f2ae1d8d"
}
```

**V5**, `error_block_amount_mismatch`. Block hash `E302C96FEE12429E63111B76A3A4ABF6D417C18AD7703F4555D746C0BE529AB5`.

```json
{
  "type": "state",
  "account": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf",
  "previous": "83B398EF77DBF8B06258E712B5BE8BCEE1A9CC23A57D41A76A1AA73BB1B8C9EB",
  "representative": "nano_3arg3asgtigae3xckabaaewkx3bzsh7nwz7jkmjos79ihyaxwphhm6qgjps4",
  "balance": "63134612580736537979864990235",
  "link": "776E05C7A2D3B5887DCE7EB2831078FCCDB9AED77EC6B27CDC05550B07D744A3",
  "link_as_account": "nano_1xug1q5t7nxoj3ywwzokiea9jz8fq8qfgzp8pbyfr3co3e5xgj755uofu8ue",
  "signature": "A5B9E03E7DC0FBF39C7202BA79A21F95F2D960B4431C4578433F981842FC81126852C351AAFB613F84BEAEBDA5FADA0A26094405D10F8216619530706839F00C",
  "work": "73eab132f2ae1d8d"
}
```

**V6**, `error_payto_link_mismatch`.

```json
{
  "type": "state",
  "account": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf",
  "previous": "1D60903EFD920FA78746E18F08C021EE7B8155205709DF5A4125BBDCF96D0BEB",
  "representative": "nano_3arg3asgtigae3xckabaaewkx3bzsh7nwz7jkmjos79ihyaxwphhm6qgjps4",
  "balance": "8787318189447476890320950701",
  "link": "A30E0A32ED41C8607AA9212843392E853FCBCB4E7CB194E35C94F07F91DE59EF",
  "link_as_account": "nano_3arg3asgtigae3xckabaaewkx3bzsh7nwz7jkmjos79ihyaxwphhm6qgjps4",
  "signature": "71ADC33C1B0BA2EF6C56909F3DC9AE6EF61EE4612EF93B118F1B2125D1704503A1F0ED79023C7983B274AFE5AC8B50659C653AC5C023A02038E4734A4F7C6E0E",
  "work": "feec391ed40f8b85"
}
```

**V7**, `error_previous_not_frontier`.

```json
{
  "type": "state",
  "account": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf",
  "previous": "DE891E21F480F772E68B61B1C7D8BF6525E5D9FAE64AD5B7BC71F9486348B943",
  "representative": "nano_3arg3asgtigae3xckabaaewkx3bzsh7nwz7jkmjos79ihyaxwphhm6qgjps4",
  "balance": "9787318189447476890320950700",
  "link": "776E05C7A2D3B5887DCE7EB2831078FCCDB9AED77EC6B27CDC05550B07D744A3",
  "link_as_account": "nano_1xug1q5t7nxoj3ywwzokiea9jz8fq8qfgzp8pbyfr3co3e5xgj755uofu8ue",
  "signature": "13811539AFC7A1918572F8672A936EE0E095F4634B0EDBB0227ACF839C0C47D2191FE04B0E7C25ABABE1884A3237E60AF06C6783C25270D3116EB12E9E5F2302",
  "work": "3f6ff9e7b7ba27a7"
}
```

**V8**, `error_invalid_work`. Block hash `4444BF3A85B80A8F0269D4E74EBE864695FEEBF77C2D9F6B415FE00D02D2E5DD`.

```json
{
  "type": "state",
  "account": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf",
  "previous": "83B398EF77DBF8B06258E712B5BE8BCEE1A9CC23A57D41A76A1AA73BB1B8C9EB",
  "representative": "nano_3arg3asgtigae3xckabaaewkx3bzsh7nwz7jkmjos79ihyaxwphhm6qgjps4",
  "balance": "64134612580736537979864990235",
  "link": "776E05C7A2D3B5887DCE7EB2831078FCCDB9AED77EC6B27CDC05550B07D744A3",
  "link_as_account": "nano_1xug1q5t7nxoj3ywwzokiea9jz8fq8qfgzp8pbyfr3co3e5xgj755uofu8ue",
  "signature": "252AA94C7BB224DE148D96FDB4FC8BF69879C1808B0B5E9D8E5498CB3BD820D46943359426949BAB5C328053ACE93C3932CD45B69B7D1B021AAA1097AF153007",
  "work": "0000000000000001"
}
```

**V9**, `error_network_mismatch`.

```json
{
  "type": "state",
  "account": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf",
  "previous": "1D60903EFD920FA78746E18F08C021EE7B8155205709DF5A4125BBDCF96D0BEB",
  "representative": "nano_3arg3asgtigae3xckabaaewkx3bzsh7nwz7jkmjos79ihyaxwphhm6qgjps4",
  "balance": "8787318189447476890320950701",
  "link": "776E05C7A2D3B5887DCE7EB2831078FCCDB9AED77EC6B27CDC05550B07D744A3",
  "link_as_account": "nano_1xug1q5t7nxoj3ywwzokiea9jz8fq8qfgzp8pbyfr3co3e5xgj755uofu8ue",
  "signature": "37B0AFA22ACE7F4B7BFBEB49C3DAF84FF6EB32766DD9791027D948E0C422AF98358B923608EA11360C2C8548FCBE94E5D58F6CAF94186E6C39FF36A24B513A0F",
  "work": "feec391ed40f8b85"
}
```

**V10**, `error_x402_version_not_supported`.

```json
{
  "type": "state",
  "account": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf",
  "previous": "1D60903EFD920FA78746E18F08C021EE7B8155205709DF5A4125BBDCF96D0BEB",
  "representative": "nano_3arg3asgtigae3xckabaaewkx3bzsh7nwz7jkmjos79ihyaxwphhm6qgjps4",
  "balance": "8787318189447476890320950701",
  "link": "776E05C7A2D3B5887DCE7EB2831078FCCDB9AED77EC6B27CDC05550B07D744A3",
  "link_as_account": "nano_1xug1q5t7nxoj3ywwzokiea9jz8fq8qfgzp8pbyfr3co3e5xgj755uofu8ue",
  "signature": "37B0AFA22ACE7F4B7BFBEB49C3DAF84FF6EB32766DD9791027D948E0C422AF98358B923608EA11360C2C8548FCBE94E5D58F6CAF94186E6C39FF36A24B513A0F",
  "work": "feec391ed40f8b85"
}
```

**V11**, `error_account_not_found`.

```json
{
  "type": "state",
  "account": "nano_1nwj688ksukwpae96tszqi4xkd66y59d89xp6kaq66jawjcz7oo5xkowcyyr",
  "previous": "0000000000000000000000000000000000000000000000000000000000000000",
  "representative": "nano_3arg3asgtigae3xckabaaewkx3bzsh7nwz7jkmjos79ihyaxwphhm6qgjps4",
  "balance": "0",
  "link": "776E05C7A2D3B5887DCE7EB2831078FCCDB9AED77EC6B27CDC05550B07D744A3",
  "link_as_account": "nano_1xug1q5t7nxoj3ywwzokiea9jz8fq8qfgzp8pbyfr3co3e5xgj755uofu8ue",
  "work": "feec391ed40f8b85",
  "signature": "BE065BC7071EE8F73DDED66E0FECABF3FCCC3F3D2F26BD75E562BCCFF44BDCDEE2EDD5FB4B20BF5C4B43D797CAE08EC39DB212DD3AB332CE12F41740304F0702"
}
```

**V12**, `error_payto_link_mismatch`.

```json
{
  "type": "state",
  "account": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf",
  "previous": "1D60903EFD920FA78746E18F08C021EE7B8155205709DF5A4125BBDCF96D0BEB",
  "representative": "nano_3arg3asgtigae3xckabaaewkx3bzsh7nwz7jkmjos79ihyaxwphhm6qgjps4",
  "balance": "8787318189447476890320950701",
  "link": "776E05C7A2D3B5887DCE7EB2831078FCCDB9AED77EC6B27CDC05550B07D744A3",
  "link_as_account": "nano_3arg3asgtigae3xckabaaewkx3bzsh7nwz7jkmjos79ihyaxwphhm6qgjps4",
  "signature": "37B0AFA22ACE7F4B7BFBEB49C3DAF84FF6EB32766DD9791027D948E0C422AF98358B923608EA11360C2C8548FCBE94E5D58F6CAF94186E6C39FF36A24B513A0F",
  "work": "feec391ed40f8b85"
}
```

</details>

### V13: a confirmed send of another amount to `payTo`, presented at the full price (check 10)

Block `34845D9CCF5F574A3CF01A77ACB3B02AC970FB5745B3A317E35524BAF62E2472` is a confirmed send of 1 raw from the payer to `payTo`. Presented with the `PaymentRequirements` of the Common inputs (`amount` `1000000000000000000000000000`), check 10 finds the block and [block_info] reports `subtype` `send` and `amount` `1`, which is not `accepted.amount`. Verification Response:

```json
{
  "isValid": false,
  "invalidReason": "error_block_amount_mismatch",
  "payer": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf"
}
```

Settlement Response. `transaction` is empty: the block is not a payment of this request.

```json
{
  "success": false,
  "errorReason": "error_block_amount_mismatch",
  "payer": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf",
  "transaction": "",
  "network": "nano:mainnet"
}
```

The same block presented with `amount` `1` in both `accepted` and `PaymentRequirements` is a replay of a settled payment, as in V2: `error_block_already_confirmed` from both routes, with the block hash in the Settlement Response's `transaction`.

<details>
<summary>`payload.block` of V13</summary>

```json
{
  "type": "state",
  "account": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf",
  "previous": "30CCB03D899B3197100E5322791E38371ED48ADF837819EA6CB1F63B34A7A1F2",
  "representative": "nano_3arg3asgtigae3xckabaaewkx3bzsh7nwz7jkmjos79ihyaxwphhm6qgjps4",
  "balance": "48738598785207476890320950700",
  "link": "776E05C7A2D3B5887DCE7EB2831078FCCDB9AED77EC6B27CDC05550B07D744A3",
  "link_as_account": "nano_1xug1q5t7nxoj3ywwzokiea9jz8fq8qfgzp8pbyfr3co3e5xgj755uofu8ue",
  "signature": "BCF4E3F690E94C5CD7A266C6091EFCA591040C9F49E9A65F744808B579AB9130F018D9CF910AA67C12ECAF78FE15D69FACB5818AA5538D53FB305AD2D6C4A401",
  "work": "9f3a100ca25db498"
}
```

</details>

### V14: the V1 block with the work placeholder (`extra.workOptional`)

The V1 `PaymentPayload` with `payload.block.work` set to `0000000000000000`. `work` is not part of the block hash, so the hash is V1's (`1D60903EFD920FA78746E18F08C021EE7B8155205709DF5A4125BBDCF96D0BEB`) and V1's signature verifies over it; the placeholder itself does not meet the send threshold. Before V1 was broadcast, a **`Facilitator`** that has signalled work generation would defer check 14 to Settlement. Presented after V1 confirmed, check 10 answers first, as in V2: `error_block_already_confirmed`.

### V15: a block built on an unconfirmed frontier, refused and then accepted unchanged (check 12)

Two sends of 1 raw from the payer to `payTo` (`PaymentRequirements.amount` is `1`): block A on the payer's confirmed frontier, block B on A's hash. A is broadcast directly to the node and B is presented while A is still unconfirmed. [account_info] at that moment:

```json
{
  "frontier": "C1DB4769A2879E49F7311484BD5E80117DB516C46EF8CD16F1A9499C8792E196",
  "confirmed_frontier": "D7A5CC4E527C53A127067A8D336BDA6DBDFC9C79E53D104ED8A3A12EAAE2A1F8",
  "balance": "43317291780736537993152545308",
  "confirmed_balance": "43317291780736537993152545309"
}
```

`previous` of B equals `frontier`, but `frontier` does not equal `confirmed_frontier`, so the second condition of check 12 fails:

```json
{
  "isValid": false,
  "invalidReason": "error_frontier_not_confirmed",
  "payer": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf"
}
```

Once A is confirmed (`frontier` = `confirmed_frontier` = `C1DB4769A2879E49F7311484BD5E80117DB516C46EF8CD16F1A9499C8792E196`) the same `PaymentPayload`, unchanged, passes Verification and settles as block `CE21A65EA5DEA3ED96882E731218A5B3F90E35E4C6F7C54EA8711A14369B623E`.

<details>
<summary>`payload.block` of V15 (block B)</summary>

```json
{
  "type": "state",
  "account": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf",
  "previous": "C1DB4769A2879E49F7311484BD5E80117DB516C46EF8CD16F1A9499C8792E196",
  "representative": "nano_3arg3asgtigae3xckabaaewkx3bzsh7nwz7jkmjos79ihyaxwphhm6qgjps4",
  "balance": "43317291780736537993152545307",
  "link": "776E05C7A2D3B5887DCE7EB2831078FCCDB9AED77EC6B27CDC05550B07D744A3",
  "link_as_account": "nano_1xug1q5t7nxoj3ywwzokiea9jz8fq8qfgzp8pbyfr3co3e5xgj755uofu8ue",
  "signature": "E1850FC859D5078D5D913B33FCE891A5B346B3655FFB442BEDDFE969F30ACF45D7B6095CA939658065F4C80E1F7456ACB89C4B14AC8E6E7D7F1A9D99B3B8BD0C",
  "work": "885456feea5b2c1d"
}
```

</details>

### V16: `accepted.amount` differs from `PaymentRequirements.amount` (check 6)

The V9 block, with `accepted.network` put back to `nano:mainnet`. Check 6 fails before any check reads the block.

| Vector | `accepted.amount` | `PaymentRequirements.amount` | `invalidReason` |
|---|---|---|---|
| V16 | `1000000000000000000000000001` (1 raw more) | `1000000000000000000000000000` | `error_amount_mismatch` |
| V16b | `999999999999999999999999999` (1 raw less) | `1000000000000000000000000000` | `error_amount_mismatch` |

### V17: a network name outside Supported Networks (check 3)

The V9 block again. `nano:dev` is not one of the Supported Networks.

| Vector | `accepted.network` | `PaymentRequirements.network` | Check that fails | `invalidReason` |
|---|---|---|---|---|
| V17 | `nano:dev` | `nano:dev` | 3 (Network Supported Check) | `error_unsupported_network` |
| V17c | `nano:dev` | `nano:mainnet` | 3 (Network Supported Check), which reads both fields and runs before check 4 | `error_unsupported_network` |

### V18: the confirmed balance is below the amount (check 13)

The payer in the state given under V3 to V12 (confirmed balance `65134612580736537979864990235`). `accepted.amount` and `PaymentRequirements.amount` are `65134612580736537979864990236`, 1 raw more than that balance, and the block sends the whole balance (`balance` `0`). Verification Response:

```json
{
  "isValid": false,
  "invalidReason": "error_not_enough_balance",
  "payer": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf"
}
```

<details>
<summary>`payload.block` of V18</summary>

```json
{
  "type": "state",
  "account": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf",
  "previous": "83B398EF77DBF8B06258E712B5BE8BCEE1A9CC23A57D41A76A1AA73BB1B8C9EB",
  "representative": "nano_3arg3asgtigae3xckabaaewkx3bzsh7nwz7jkmjos79ihyaxwphhm6qgjps4",
  "balance": "0",
  "link": "776E05C7A2D3B5887DCE7EB2831078FCCDB9AED77EC6B27CDC05550B07D744A3",
  "link_as_account": "nano_1xug1q5t7nxoj3ywwzokiea9jz8fq8qfgzp8pbyfr3co3e5xgj755uofu8ue",
  "signature": "4E13AC4FF1AA7123A84A2FC8D1D51CC9671E7C5B2D736EAC80CF56436A97BFD60D7C1C143DF018850AFE51D822BEADFB1D8F165F5F8DED06C17D599FC12DE40F",
  "work": "73eab132f2ae1d8d"
}
```

</details>

### V19: a second Settlement attempt for a block that is awaiting confirmation

A send of 1 raw from the payer, in the state given under V3 to V12, to `nano_1imzysweb4mbuek7x9xwoyjgxffm4ze7jtzwdxad3j69toy7dged8595oiq6` (`amount` `1` and that `payTo` in both `accepted` and `PaymentRequirements`). The first Settlement broadcasts the block, and the **`Facilitator`**'s wait for confirmation ends before the node confirms it. Settlement Response:

```json
{
  "success": false,
  "errorReason": "settlement_pending",
  "payer": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf",
  "transaction": "7DB14D0D2E9EE11269D83F33626C300447CD04FEE008582963D8C5E8A3BBA1D8",
  "network": "nano:mainnet"
}
```

The same request sent to Settlement again while the block is still unconfirmed gets the same response. After the block is confirmed, Verification of the same request answers `error_block_already_confirmed`, and every further Settlement answers:

```json
{
  "success": false,
  "errorReason": "error_block_already_confirmed",
  "payer": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf",
  "transaction": "7DB14D0D2E9EE11269D83F33626C300447CD04FEE008582963D8C5E8A3BBA1D8",
  "network": "nano:mainnet"
}
```

No attempt after the first answers `success: true`. The block is confirmed on the main network as `7DB14D0D2E9EE11269D83F33626C300447CD04FEE008582963D8C5E8A3BBA1D8`.

<details>
<summary>`payload.block` of V19</summary>

```json
{
  "type": "state",
  "account": "nano_1i3y944esngqw6wb6ia68dotj4yuqctch9kx8ct65twt8ewi4rdcfgax7ggf",
  "previous": "83B398EF77DBF8B06258E712B5BE8BCEE1A9CC23A57D41A76A1AA73BB1B8C9EB",
  "representative": "nano_3arg3asgtigae3xckabaaewkx3bzsh7nwz7jkmjos79ihyaxwphhm6qgjps4",
  "balance": "65134612580736537979864990234",
  "link": "427FF678C48A69DB245E9FBCAFA2EEB5B317D858EBFC5F50B0C487D57C55B98B",
  "link_as_account": "nano_1imzysweb4mbuek7x9xwoyjgxffm4ze7jtzwdxad3j69toy7dged8595oiq6",
  "signature": "47CDAAC7DCD90F8DB3EE607BED88AF09443EAEA8249A6FD1E547A142524E0EEC4213B4601F1353411F3DB6F4C850189B8724FAECF355901AA5E15F1AE5A3F708",
  "work": "73eab132f2ae1d8d"
}
```

</details>
