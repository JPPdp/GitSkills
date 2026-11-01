# FBI Case Number Decoder

FBI case numbers follow a structured format that encodes useful information for validation. Format:

```
NNN[L]-XX-NNNNNNN
│   │  │  │
│   │  │  └─ Case serial number
│   │  └──── Two-letter field office code
│   └─────── Optional sub-classification letter
└─────────── Three-digit classification code
```

Example: `266Q-SU-1234567`
- `266` = Classification code (Acts of Terrorism, Domestic)
- `Q` = Sub-classification letter (specific program/initiative)
- `SU` = Salt Lake City field office
- `1234567` = Case serial number

## How to use this for validation

1. **Decode the classification** and confirm it aligns with the stated offense or statutory authority on the subpoena. Misalignment isn't proof of fraud (FBI internal classifications and statutory predicates don't always map one-to-one) but it's a fair question to raise during the verification call.
2. **Confirm the field office code** matches the issuing office listed on the document. A subpoena from "FBI Salt Lake City" with a `NY` field office code in the case number is a red flag.
3. **Use during verification call** to ask the agent to confirm details a scammer wouldn't easily know.

## Common FBI Classification Codes

This is a partial list of classifications that ISPs commonly see. The FBI maintains 281 classifications total; see <https://www.fbi.gov/how-we-can-help-you/more-fbi-services-and-information/freedom-of-information-privacy-act/fbi-privacy-act-systems/63-fr-8659> for the full published list.

| Code | Classification | Typical Authority for Subscriber Records |
|------|---------------|------------------------------------------|
| 91 | Bank Robbery / Bank Burglary | Grand jury subpoena, search warrant |
| 92 | Racketeer Influenced and Corrupt Organizations (RICO) | Grand jury subpoena, search warrant |
| 174 | Bombing Matters | § 3486 (terrorism context), warrant |
| 196 | Fraud Against the Government | Grand jury subpoena |
| 245 | Drug Investigative Task Force | Grand jury subpoena, warrant |
| 252 | Violent Crimes Against Children | § 3486, warrant |
| 263 | Office of Professional Responsibility Matters | Internal, rare for ISPs |
| 264 | Computer Fraud and Abuse Act / ECPA | Grand jury subpoena, § 2703(d), warrant |
| 265 | Acts of Terrorism, International | § 3486 (terrorism), warrant |
| **266** | **Acts of Terrorism, Domestic** | § 3486 (terrorism), warrant |
| 281 | Bank Fraud | Grand jury subpoena, warrant |
| 305 | Innocent Images / Online Child Exploitation | § 3486 (CSAM), warrant |
| 318 | Wire Fraud | Grand jury subpoena, warrant |

## Common Field Office Codes

| Code | Field Office |
|------|--------------|
| AL | Albany |
| AQ | Albuquerque |
| AT | Atlanta |
| BA | Baltimore |
| BS | Boston |
| BU | Buffalo |
| CE | Charlotte |
| CG | Chicago |
| CI | Cincinnati |
| CV | Cleveland |
| CO | Columbia |
| DL | Dallas |
| DN | Denver |
| DE | Detroit |
| EP | El Paso |
| HN | Honolulu |
| HO | Houston |
| IP | Indianapolis |
| JK | Jackson |
| JN | Jacksonville |
| KC | Kansas City |
| KX | Knoxville |
| LV | Las Vegas |
| LR | Little Rock |
| LA | Los Angeles |
| LS | Louisville |
| ME | Memphis |
| MM | Miami |
| MW | Milwaukee |
| MP | Minneapolis |
| MO | Mobile |
| NK | Newark |
| NH | New Haven |
| NO | New Orleans |
| NY | New York |
| NF | Norfolk |
| OC | Oklahoma City |
| OM | Omaha |
| PH | Philadelphia |
| PX | Phoenix |
| PG | Pittsburgh |
| PD | Portland |
| RH | Richmond |
| SC | Sacramento |
| SL | St. Louis |
| SI | Salt Lake City *(see note)* |
| **SU** | **Salt Lake City** *(current code)* |
| SA | San Antonio |
| SD | San Diego |
| SF | San Francisco |
| SJ | San Juan |
| SE | Seattle |
| SP | Springfield |
| TP | Tampa |
| WF | Washington Field Office |

**Note:** Field office codes have changed over time. Historical case numbers may use older codes. The current Salt Lake City code is `SU`.

## What this tells you

The case number is internal FBI bookkeeping, not legal authority on its own. But if the components are inconsistent (e.g., a classification code that doesn't match the stated investigation type, or a field office code that doesn't match the issuing office), that's a question to raise on the verification call. A legitimate agent will know exactly what their own case number means and can explain any apparent inconsistency. A scammer will deflect or get the answer wrong.
