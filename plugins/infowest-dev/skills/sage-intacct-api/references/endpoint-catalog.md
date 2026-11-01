# Sage Intacct REST endpoint catalog

Generated 2026-10-12 by `scripts/build_endpoint_catalog.py` from Sage's combined OpenAPI spec (info.version 1, 1184 paths). Do not hand-edit; rerun the script after a quarterly release.

Paths are relative to `https://api.intacct.com/ia/api/v1`. An object name for the query and model services is the path after `/objects/` without `/{key}` (e.g. `inventory-control/item`). Methods other than GET are listed for completeness; the bundled CLI only reads.

## Contents

- [objects/accounts-payable](#objectsaccounts-payable) (65)
- [objects/accounts-receivable](#objectsaccounts-receivable) (94)
- [objects/acounts-payable](#objectsacounts-payable) (1)
- [objects/cash-management](#objectscash-management) (108)
- [objects/company-config](#objectscompany-config) (108)
- [objects/consolidation](#objectsconsolidation) (22)
- [objects/construction](#objectsconstruction) (102)
- [objects/construction-forecasting](#objectsconstruction-forecasting) (16)
- [objects/contracts](#objectscontracts) (70)
- [objects/core](#objectscore) (11)
- [objects/expenses](#objectsexpenses) (26)
- [objects/fixed-assets](#objectsfixed-assets) (26)
- [objects/general-ledger](#objectsgeneral-ledger) (100)
- [objects/inventory-control](#objectsinventory-control) (114)
- [objects/order-entry](#objectsorder-entry) (62)
- [objects/projects](#objectsprojects) (34)
- [objects/purchasing](#objectspurchasing) (60)
- [objects/reports](#objectsreports) (6)
- [objects/tax](#objectstax) (30)
- [objects/time](#objectstime) (12)
- [services/bulk](#servicesbulk) (2)
- [services/cash-management](#servicescash-management) (1)
- [services/company-config](#servicescompany-config) (2)
- [services/consolidation](#servicesconsolidation) (2)
- [services/construction-forecasting](#servicesconstruction-forecasting) (17)
- [services/contracts](#servicescontracts) (2)
- [services/core](#servicescore) (7)
- [services/reports](#servicesreports) (11)
- [workflows/accounts-payable](#workflowsaccounts-payable) (18)
- [workflows/accounts-receivable](#workflowsaccounts-receivable) (13)
- [workflows/cash-management](#workflowscash-management) (11)
- [workflows/company-config](#workflowscompany-config) (1)
- [workflows/contracts](#workflowscontracts) (23)
- [workflows/expenses](#workflowsexpenses) (2)
- [workflows/general-ledger](#workflowsgeneral-ledger) (1)
- [workflows/order-entry](#workflowsorder-entry) (1)
- [workflows/purchasing](#workflowspurchasing) (3)

## objects/accounts-payable

| Path | Methods | Summary |
|---|---|---|
| `/objects/accounts-payable/account-label` | GET,POST | List account labels |
| `/objects/accounts-payable/account-label/{key}` | GET,PATCH,DELETE | Get an account label |
| `/objects/accounts-payable/adjustment` | GET,POST | List adjustments |
| `/objects/accounts-payable/adjustment-line` | GET,POST | List adjustment lines |
| `/objects/accounts-payable/adjustment-line/{key}` | GET,PATCH,DELETE | Get an adjustment line |
| `/objects/accounts-payable/adjustment-summary` | GET | List adjustment summaries |
| `/objects/accounts-payable/adjustment-summary/{key}` | GET | Get an adjustment summary |
| `/objects/accounts-payable/adjustment-tax-entry` | GET | List adjustment tax entries |
| `/objects/accounts-payable/adjustment-tax-entry/{key}` | GET | Get an adjustment tax entry |
| `/objects/accounts-payable/adjustment/{key}` | GET,PATCH,DELETE | Get an adjustment |
| `/objects/accounts-payable/advance` | GET,POST | List advances |
| `/objects/accounts-payable/advance-line` | GET | List advance lines |
| `/objects/accounts-payable/advance-line/{key}` | GET,POST,PATCH,DELETE | Get an advance line |
| `/objects/accounts-payable/advance/{key}` | GET,PATCH,DELETE | Get an advance |
| `/objects/accounts-payable/amortization-template` | GET,POST | List amortization templates |
| `/objects/accounts-payable/amortization-template/{key}` | GET,PATCH,DELETE | Get an amortization template |
| `/objects/accounts-payable/bill` | GET,POST | List bills |
| `/objects/accounts-payable/bill-line` | GET,POST | List bill lines |
| `/objects/accounts-payable/bill-line/{key}` | GET,PATCH,DELETE | Get a bill line |
| `/objects/accounts-payable/bill-summary` | GET | List bill summaries |
| `/objects/accounts-payable/bill-summary/{key}` | GET | Get a bill summary |
| `/objects/accounts-payable/bill-tax-entry` | GET | List bill tax entries |
| `/objects/accounts-payable/bill-tax-entry/{key}` | GET | Get a bill tax entry |
| `/objects/accounts-payable/bill/{key}` | GET,PATCH,DELETE | Get a bill |
| `/objects/accounts-payable/check-run` | GET,POST | List check runs |
| `/objects/accounts-payable/check-run/{key}` | GET,PATCH,DELETE | Get a check run |
| `/objects/accounts-payable/joint-payee` | GET,POST | List joint payees |
| `/objects/accounts-payable/payment` | GET,POST | List payments |
| `/objects/accounts-payable/payment-detail` | GET | List payment details |
| `/objects/accounts-payable/payment-detail/{key}` | GET | Get a payment detail |
| `/objects/accounts-payable/payment-line` | GET | List payment lines |
| `/objects/accounts-payable/payment-line/{key}` | GET | Get a payment line |
| `/objects/accounts-payable/payment/{key}` | GET,PATCH,DELETE | Get a payment |
| `/objects/accounts-payable/recurring-bill` | GET,POST | List recurring bills |
| `/objects/accounts-payable/recurring-bill-line` | GET,POST | List recurring bill lines |
| `/objects/accounts-payable/recurring-bill-line/{key}` | GET,PATCH,DELETE | Get a recurring bill line |
| `/objects/accounts-payable/recurring-bill-tax-entry` | GET | List recurring bill tax entries |
| `/objects/accounts-payable/recurring-bill-tax-entry/{key}` | GET | Get a recurring bill tax entry |
| `/objects/accounts-payable/recurring-bill/{key}` | GET,PATCH,DELETE | Get a recurring bill |
| `/objects/accounts-payable/summary` | GET,POST | List summaries |
| `/objects/accounts-payable/summary/{key}` | GET,PATCH,DELETE | Get a summary |
| `/objects/accounts-payable/term` | GET,POST | List terms |
| `/objects/accounts-payable/term/{key}` | GET,PATCH,DELETE | Get a term |
| `/objects/accounts-payable/vendor` | GET,POST | List vendors |
| `/objects/accounts-payable/vendor-account-number` | GET,POST | List vendor account numbers |
| `/objects/accounts-payable/vendor-account-number/{key}` | GET,PATCH,DELETE | Get a vendor account number |
| `/objects/accounts-payable/vendor-bank-file-setup` | GET | List vendor bank file setup objects |
| `/objects/accounts-payable/vendor-bank-file-setup/{key}` | GET | Get a vendor bank file setup object |
| `/objects/accounts-payable/vendor-contact` | GET,POST | List vendor contacts |
| `/objects/accounts-payable/vendor-contact/{key}` | GET,PATCH,DELETE | Get a vendor contact |
| `/objects/accounts-payable/vendor-email-template` | GET,POST | List vendor email templates |
| `/objects/accounts-payable/vendor-email-template/{key}` | GET,PATCH,DELETE | Get a vendor email template |
| `/objects/accounts-payable/vendor-group` | GET,POST | List vendor groups |
| `/objects/accounts-payable/vendor-group/{key}` | GET,PATCH,DELETE | Get a vendor group |
| `/objects/accounts-payable/vendor-payment-provider` | GET,POST | List vendor payment providers |
| `/objects/accounts-payable/vendor-payment-provider/{key}` | GET,PATCH | Get a vendor payment provider |
| `/objects/accounts-payable/vendor-restricted-department` | GET | List vendor restricted departments |
| `/objects/accounts-payable/vendor-restricted-department/{key}` | GET | Get a vendor restricted department |
| `/objects/accounts-payable/vendor-restricted-location` | GET | List vendor restricted locations |
| `/objects/accounts-payable/vendor-restricted-location/{key}` | GET | Get a vendor restricted location |
| `/objects/accounts-payable/vendor-total` | GET | List vendor totals |
| `/objects/accounts-payable/vendor-total/{key}` | GET | Get a vendor total |
| `/objects/accounts-payable/vendor-type` | GET,POST | List vendor types |
| `/objects/accounts-payable/vendor-type/{key}` | GET,PATCH,DELETE | Get a vendor type |
| `/objects/accounts-payable/vendor/{key}` | GET,PATCH,DELETE | Get a vendor |

## objects/accounts-receivable

| Path | Methods | Summary |
|---|---|---|
| `/objects/accounts-receivable/account-label` | GET,POST | List account labels |
| `/objects/accounts-receivable/account-label/{key}` | GET,PATCH,DELETE | Get an account label |
| `/objects/accounts-receivable/adjustment` | GET,POST | List adjustments |
| `/objects/accounts-receivable/adjustment-line` | GET,POST | List adjustment lines |
| `/objects/accounts-receivable/adjustment-line/{key}` | GET,PATCH,DELETE | Get an adjustment line |
| `/objects/accounts-receivable/adjustment-tax-entry` | GET | List adjustment tax entries |
| `/objects/accounts-receivable/adjustment-tax-entry/{key}` | GET | Get an adjustment tax entry |
| `/objects/accounts-receivable/adjustment/{key}` | GET,PATCH,DELETE | Get an adjustment |
| `/objects/accounts-receivable/advance` | GET,POST | List advances |
| `/objects/accounts-receivable/advance-line` | GET,POST | List advance lines |
| `/objects/accounts-receivable/advance-line/{key}` | GET,PATCH | Get an advance line |
| `/objects/accounts-receivable/advance/{key}` | GET,PATCH,DELETE | Get an advance |
| `/objects/accounts-receivable/billback-template` | GET,POST | List bill back templates |
| `/objects/accounts-receivable/billback-template-line` | GET,POST | List bill back template lines |
| `/objects/accounts-receivable/billback-template-line/{key}` | GET,PATCH,DELETE | Get a bill back template line |
| `/objects/accounts-receivable/billback-template/{key}` | GET,PATCH,DELETE | Get a bill back template |
| `/objects/accounts-receivable/customer` | GET,POST | List customers |
| `/objects/accounts-receivable/customer-contact` | GET | List customer contacts |
| `/objects/accounts-receivable/customer-contact/{key}` | GET | Get a customer contact |
| `/objects/accounts-receivable/customer-electronic-payment` | GET | List customer electronic payments |
| `/objects/accounts-receivable/customer-electronic-payment/{key}` | GET | Get a customer electronic payment |
| `/objects/accounts-receivable/customer-email-template` | GET,POST | List customer email templates |
| `/objects/accounts-receivable/customer-email-template/{key}` | GET,PATCH,DELETE | Get a customer email template |
| `/objects/accounts-receivable/customer-group` | GET,POST | List customer groups |
| `/objects/accounts-receivable/customer-group/{key}` | GET,PATCH,DELETE | Get a customer group |
| `/objects/accounts-receivable/customer-item-cross-reference` | GET,POST | List customer item cross references |
| `/objects/accounts-receivable/customer-item-cross-reference/{key}` | GET,PATCH,DELETE | Get a customer item cross reference |
| `/objects/accounts-receivable/customer-message` | GET,POST | List customer messages |
| `/objects/accounts-receivable/customer-message/{key}` | GET,PATCH | Get a customer message |
| `/objects/accounts-receivable/customer-refund` | GET,POST | List customer refunds |
| `/objects/accounts-receivable/customer-refund-detail` | GET | List customer refund details |
| `/objects/accounts-receivable/customer-refund-detail/{key}` | GET | Get customer refund details |
| `/objects/accounts-receivable/customer-refund-line` | GET | List customer refund lines |
| `/objects/accounts-receivable/customer-refund-line/{key}` | GET | Get a customer refund line |
| `/objects/accounts-receivable/customer-refund/{key}` | GET,PATCH,DELETE | Get a customer refund |
| `/objects/accounts-receivable/customer-restricted-department` | GET | List customer restricted departments |
| `/objects/accounts-receivable/customer-restricted-department/{key}` | GET | Get a customer restricted department |
| `/objects/accounts-receivable/customer-restricted-location` | GET | List customer restricted locations |
| `/objects/accounts-receivable/customer-restricted-location/{key}` | GET | Get a customer restricted location |
| `/objects/accounts-receivable/customer-total` | GET | List customer totals |
| `/objects/accounts-receivable/customer-total/{key}` | GET | Get a customer total |
| `/objects/accounts-receivable/customer-type` | GET,POST | List customer types |
| `/objects/accounts-receivable/customer-type/{key}` | GET,PATCH,DELETE | Get a customer type |
| `/objects/accounts-receivable/customer/{key}` | GET,PATCH,DELETE | Get a customer |
| `/objects/accounts-receivable/delivery-history` | GET | List delivery histories |
| `/objects/accounts-receivable/delivery-history/{key}` | GET | Get a delivery history |
| `/objects/accounts-receivable/dunning-customer` | GET | List dunning customers |
| `/objects/accounts-receivable/dunning-customer/{key}` | GET | Get a dunning customer |
| `/objects/accounts-receivable/dunning-invoice` | GET | List dunning invoices |
| `/objects/accounts-receivable/dunning-invoice/{key}` | GET | Get a dunning invoice |
| `/objects/accounts-receivable/dunning-level` | GET,POST | List dunning levels |
| `/objects/accounts-receivable/dunning-level/{key}` | GET,PATCH,DELETE | Get a dunning level |
| `/objects/accounts-receivable/dunning-notice` | GET,POST | List dunning notices |
| `/objects/accounts-receivable/dunning-notice/{key}` | GET | Get a dunning notice |
| `/objects/accounts-receivable/invoice` | GET,POST | List invoices |
| `/objects/accounts-receivable/invoice-line` | GET,POST | List invoice lines |
| `/objects/accounts-receivable/invoice-line/{key}` | GET,PATCH,DELETE | Get an invoice line |
| `/objects/accounts-receivable/invoice-summary` | GET | List invoice summaries |
| `/objects/accounts-receivable/invoice-summary/{key}` | GET | Get an invoice summary |
| `/objects/accounts-receivable/invoice-tax-entry` | GET | List invoice tax entries |
| `/objects/accounts-receivable/invoice-tax-entry/{key}` | GET | Get an invoice tax entry |
| `/objects/accounts-receivable/invoice/{key}` | GET,PATCH,DELETE | Get an invoice |
| `/objects/accounts-receivable/manual-deposit` | GET,POST | List manual deposits |
| `/objects/accounts-receivable/manual-deposit-line` | GET | List manual deposit lines |
| `/objects/accounts-receivable/manual-deposit-line/{key}` | GET | Get a manual deposit line |
| `/objects/accounts-receivable/manual-deposit-summary` | GET | List manual deposit summaries |
| `/objects/accounts-receivable/manual-deposit-summary/{key}` | GET | Get a manual deposit summary |
| `/objects/accounts-receivable/manual-deposit/{key}` | GET | Get a manual deposit |
| `/objects/accounts-receivable/payment` | GET,POST | List payments |
| `/objects/accounts-receivable/payment-detail` | GET | List payment details |
| `/objects/accounts-receivable/payment-detail/{key}` | GET | Get payment details |
| `/objects/accounts-receivable/payment-line` | GET | List payment lines |
| `/objects/accounts-receivable/payment-line/{key}` | GET | Get a payment line |
| `/objects/accounts-receivable/payment-summary` | GET,POST | List payment summaries |
| `/objects/accounts-receivable/payment-summary/{key}` | GET,PATCH,DELETE | Get a payment summary |
| `/objects/accounts-receivable/payment/{key}` | GET,DELETE | Get a payment |
| `/objects/accounts-receivable/recurring-invoice` | GET,POST | List recurring invoices |
| `/objects/accounts-receivable/recurring-invoice-line` | GET,POST | List recurring invoice lines |
| `/objects/accounts-receivable/recurring-invoice-line/{key}` | GET,PATCH,DELETE | Get a recurring invoice line |
| `/objects/accounts-receivable/recurring-invoice-tax-entry` | GET | List recurring invoice tax entries |
| `/objects/accounts-receivable/recurring-invoice-tax-entry/{key}` | GET | Get a recurring invoice tax entry |
| `/objects/accounts-receivable/recurring-invoice/{key}` | GET,PATCH,DELETE | Get a recurring invoice |
| `/objects/accounts-receivable/revenue-recognition-template` | GET,POST | List revenue recognition templates |
| `/objects/accounts-receivable/revenue-recognition-template/{key}` | GET,PATCH,DELETE | Get a revenue recognition template |
| `/objects/accounts-receivable/shipping-method` | GET,POST | List shipping methods |
| `/objects/accounts-receivable/shipping-method/{key}` | GET,PATCH,DELETE | Get a shipping method |
| `/objects/accounts-receivable/summary` | GET,POST | List summaries |
| `/objects/accounts-receivable/summary/{key}` | GET,PATCH,DELETE | Get a summary |
| `/objects/accounts-receivable/term` | GET,POST | List terms |
| `/objects/accounts-receivable/term/{key}` | GET,PATCH,DELETE | Get a term |
| `/objects/accounts-receivable/territory` | GET,POST | List territories |
| `/objects/accounts-receivable/territory-group` | GET,POST | List territory groups |
| `/objects/accounts-receivable/territory-group/{key}` | GET,PATCH,DELETE | Get a territory group |
| `/objects/accounts-receivable/territory/{key}` | GET,PATCH,DELETE | Get a territory |

## objects/acounts-payable

| Path | Methods | Summary |
|---|---|---|
| `/objects/acounts-payable/joint-payee/{key}` | GET,PATCH,DELETE | Get a joint payee |

## objects/cash-management

| Path | Methods | Summary |
|---|---|---|
| `/objects/cash-management/ar-advance-txn-line-template` | GET | List AR advance transaction line templates |
| `/objects/cash-management/ar-advance-txn-line-template/{key}` | GET | Get an AR advance transaction line template |
| `/objects/cash-management/ar-advance-txn-template` | GET,POST | List AR advance transaction templates |
| `/objects/cash-management/ar-advance-txn-template/{key}` | GET,PATCH,DELETE | Get an AR advance transaction template |
| `/objects/cash-management/bank-account` | GET | List bank accounts |
| `/objects/cash-management/bank-account/{key}` | GET | Get a bank account |
| `/objects/cash-management/bank-fee` | GET,POST | List bank fees |
| `/objects/cash-management/bank-fee-line` | GET | List bank fee lines |
| `/objects/cash-management/bank-fee-line/{key}` | GET | Get a bank fee line |
| `/objects/cash-management/bank-fee-tax-entry` | GET | List bank fee tax entries |
| `/objects/cash-management/bank-fee-tax-entry/{key}` | GET | Get a bank fee tax entry |
| `/objects/cash-management/bank-fee/{key}` | GET,PATCH | Get a bank fee |
| `/objects/cash-management/bank-feed` | GET,POST | List bank feeds |
| `/objects/cash-management/bank-feed/{key}` | GET,DELETE | Get a bank feed |
| `/objects/cash-management/bank-file` | GET | List bank files |
| `/objects/cash-management/bank-file-detail` | GET | List bank file details |
| `/objects/cash-management/bank-file-detail/{key}` | GET | Get a bank file detail object |
| `/objects/cash-management/bank-file/{key}` | GET,DELETE | Get a bank file |
| `/objects/cash-management/bank-reconciliation` | GET,POST | List bank reconciliations |
| `/objects/cash-management/bank-reconciliation-record` | GET | List bank reconciliation records |
| `/objects/cash-management/bank-reconciliation-record/{key}` | GET | Get a bank reconciliation record |
| `/objects/cash-management/bank-reconciliation/{key}` | GET | Get a bank reconciliation |
| `/objects/cash-management/bank-transaction` | GET | List bank transactions |
| `/objects/cash-management/bank-transaction/{key}` | GET | Get a bank transaction |
| `/objects/cash-management/bank-txn-assignment-rule` | GET,POST | List bank transaction assignment rules |
| `/objects/cash-management/bank-txn-assignment-rule-filter` | GET | List bank transaction assignment rule filters |
| `/objects/cash-management/bank-txn-assignment-rule-filter/{key}` | GET | Get a bank transaction assignment rule filter |
| `/objects/cash-management/bank-txn-assignment-rule/{key}` | GET,PATCH,DELETE | Get a bank transaction assignment rule |
| `/objects/cash-management/bank-txn-rule` | GET,POST | List bank transaction rules |
| `/objects/cash-management/bank-txn-rule-filter` | GET | List bank transaction rule filters |
| `/objects/cash-management/bank-txn-rule-filter/{key}` | GET | Get a bank transaction rule filter |
| `/objects/cash-management/bank-txn-rule-group` | GET | List bank transaction rule groups |
| `/objects/cash-management/bank-txn-rule-group/{key}` | GET | Get a bank transaction rule group |
| `/objects/cash-management/bank-txn-rule-map` | GET | List bank transaction rule maps |
| `/objects/cash-management/bank-txn-rule-map/{key}` | GET,DELETE | Get a bank transaction rule map |
| `/objects/cash-management/bank-txn-rule-match` | GET | List bank transaction rule matches |
| `/objects/cash-management/bank-txn-rule-match/{key}` | GET | Get a bank transaction rule match entry |
| `/objects/cash-management/bank-txn-rule-set` | GET,POST | List bank transaction rule sets |
| `/objects/cash-management/bank-txn-rule-set-run-detail` | GET | List bank transaction rule set run details |
| `/objects/cash-management/bank-txn-rule-set-run-detail/{key}` | GET | Get a bank transaction rule set run detail |
| `/objects/cash-management/bank-txn-rule-set-run-log` | GET,POST | List bank transaction rule set run logs |
| `/objects/cash-management/bank-txn-rule-set-run-log/{key}` | GET | Get a bank transaction rule set run log |
| `/objects/cash-management/bank-txn-rule-set/{key}` | GET,PATCH,DELETE | Get a bank transaction rule set |
| `/objects/cash-management/bank-txn-rule/{key}` | GET,PATCH,DELETE | Get a bank transaction rule |
| `/objects/cash-management/checking-account` | GET,POST | List checking accounts |
| `/objects/cash-management/checking-account/{key}` | GET,PATCH,DELETE | Get a checking account |
| `/objects/cash-management/credit-card-account` | GET,POST | List credit card accounts |
| `/objects/cash-management/credit-card-account/{key}` | GET,PATCH,DELETE | Get a credit card account |
| `/objects/cash-management/credit-card-fee` | GET,POST | List credit card fees |
| `/objects/cash-management/credit-card-fee-line` | GET | List credit card fee lines |
| `/objects/cash-management/credit-card-fee-line/{key}` | GET | Get a credit card fee line |
| `/objects/cash-management/credit-card-fee-tax-entry` | GET | List credit card fee tax entries |
| `/objects/cash-management/credit-card-fee-tax-entry/{key}` | GET | Get a credit card fee tax entry |
| `/objects/cash-management/credit-card-fee/{key}` | GET,PATCH | Get a credit card fee |
| `/objects/cash-management/credit-card-reconciliation` | GET,POST | List credit card reconciliations |
| `/objects/cash-management/credit-card-reconciliation-record` | GET | List credit card reconciliation records |
| `/objects/cash-management/credit-card-reconciliation-record/{key}` | GET | Get a credit card reconciliation record |
| `/objects/cash-management/credit-card-reconciliation/{key}` | GET,DELETE | Get a credit card reconciliation |
| `/objects/cash-management/credit-card-txn` | GET,POST | List credit card transactions |
| `/objects/cash-management/credit-card-txn-line` | GET | List credit card transaction lines |
| `/objects/cash-management/credit-card-txn-line-template` | GET | List credit card transaction line templates |
| `/objects/cash-management/credit-card-txn-line-template/{key}` | GET | Get a credit card transaction line template |
| `/objects/cash-management/credit-card-txn-line/{key}` | GET | Get a credit card transaction line |
| `/objects/cash-management/credit-card-txn-tax-entry` | GET | List credit card transaction tax entries |
| `/objects/cash-management/credit-card-txn-tax-entry/{key}` | GET | Get a credit card transaction tax entry |
| `/objects/cash-management/credit-card-txn-template` | GET,POST | List credit card transaction templates |
| `/objects/cash-management/credit-card-txn-template/{key}` | GET,PATCH,DELETE | Get a credit card transaction template |
| `/objects/cash-management/credit-card-txn/{key}` | GET,PATCH,DELETE | Get a credit card transaction |
| `/objects/cash-management/deposit` | GET,POST | List deposits |
| `/objects/cash-management/deposit-detail` | GET | List deposit details |
| `/objects/cash-management/deposit-detail/{key}` | GET | Get a deposit detail |
| `/objects/cash-management/deposit-line` | GET | List deposit lines |
| `/objects/cash-management/deposit-line/{key}` | GET | Get a deposit line |
| `/objects/cash-management/deposit/{key}` | GET | Get a deposit |
| `/objects/cash-management/financial-institution` | GET,POST | List financial institutions |
| `/objects/cash-management/financial-institution/{key}` | GET,PATCH,DELETE | Get a financial institution |
| `/objects/cash-management/funds-transfer` | GET,POST | List funds transfers |
| `/objects/cash-management/funds-transfer-line` | GET | List funds transfer lines |
| `/objects/cash-management/funds-transfer-line/{key}` | GET | Get a funds transfer line |
| `/objects/cash-management/funds-transfer/{key}` | GET | Get a funds transfer |
| `/objects/cash-management/initial-open-item` | GET | List initial open items |
| `/objects/cash-management/initial-open-item/{key}` | GET | Get an initial open item |
| `/objects/cash-management/journal-entry-line-template` | GET | List journal entry line templates |
| `/objects/cash-management/journal-entry-line-template/{key}` | GET | Get a journal entry line template |
| `/objects/cash-management/journal-entry-template` | GET,POST | List journal entry templates |
| `/objects/cash-management/journal-entry-template/{key}` | GET,PATCH,DELETE | Get a journal entry template |
| `/objects/cash-management/other-receipt` | GET,POST | List other receipts |
| `/objects/cash-management/other-receipt-line` | GET | List other receipt lines |
| `/objects/cash-management/other-receipt-line/{key}` | GET | Get an other receipt line |
| `/objects/cash-management/other-receipt-tax-entry` | GET | List other receipts tax entries |
| `/objects/cash-management/other-receipt-tax-entry/{key}` | GET | Get other receipt tax entries |
| `/objects/cash-management/other-receipt/{key}` | GET,PATCH,DELETE | Get an other receipt |
| `/objects/cash-management/payment-provider` | GET | List payment providers |
| `/objects/cash-management/payment-provider-bank-account` | GET,POST | List payment provider bank accounts |
| `/objects/cash-management/payment-provider-bank-account/{key}` | GET,PATCH | Get a payment provider bank account |
| `/objects/cash-management/payment-provider/{key}` | GET | Get a payment provider |
| `/objects/cash-management/provider-payment-method` | GET | List provider payment methods |
| `/objects/cash-management/provider-payment-method/{key}` | GET | Get a provider payment method |
| `/objects/cash-management/received-payment` | GET,POST | List received payments |
| `/objects/cash-management/received-payment-line` | GET | List received payment lines |
| `/objects/cash-management/received-payment-line/{key}` | GET | Get a received payment line |
| `/objects/cash-management/received-payment/{key}` | GET | Get a received payment |
| `/objects/cash-management/reconciliation-source-record` | GET | List account reconciliation source records |
| `/objects/cash-management/reconciliation-source-record/{key}` | GET | Get an account reconciliation source record |
| `/objects/cash-management/savings-account` | GET,POST | List savings accounts |
| `/objects/cash-management/savings-account/{key}` | GET,PATCH,DELETE | Get a savings account |
| `/objects/cash-management/undeposited-fund` | GET | List undeposited funds |
| `/objects/cash-management/undeposited-fund/{key}` | GET | Get an undeposited fund |

## objects/company-config

| Path | Methods | Summary |
|---|---|---|
| `/objects/company-config/advanced-audit-history` | GET | List advanced audit histories |
| `/objects/company-config/advanced-audit-history/{key}` | GET | Get an advanced audit history |
| `/objects/company-config/advanced-consolidation-preference/setup` | GET,POST,PATCH | Get advanced consolidation preferences |
| `/objects/company-config/affiliate-entity` | GET | List affiliate entities |
| `/objects/company-config/affiliate-entity-group` | GET,POST | List affiliate entity groups |
| `/objects/company-config/affiliate-entity-group/{key}` | GET,PATCH,DELETE | Get an affiliate entity group |
| `/objects/company-config/affiliate-entity/{key}` | GET | Get an affiliate entity |
| `/objects/company-config/attachment` | GET,POST | List attachments |
| `/objects/company-config/attachment/{key}` | GET,PATCH,DELETE | Get an attachment |
| `/objects/company-config/audit-history` | GET | List audit histories |
| `/objects/company-config/audit-history/{key}` | GET | Get an audit history |
| `/objects/company-config/class` | GET,POST | List classes |
| `/objects/company-config/class-group` | GET,POST | List class groups |
| `/objects/company-config/class-group/{key}` | GET,PATCH,DELETE | Get the details of a class group |
| `/objects/company-config/class/{key}` | GET,PATCH,DELETE | Get a class |
| `/objects/company-config/cloud-storage` | GET,POST | List cloud storage |
| `/objects/company-config/cloud-storage/{key}` | GET,PATCH,DELETE | Get a cloud storage |
| `/objects/company-config/company-message` | GET,POST | List company messages |
| `/objects/company-config/company-message/{key}` | GET,PATCH,DELETE | Get a company message |
| `/objects/company-config/company-preference/{key}` | GET,PATCH | Get company preferences |
| `/objects/company-config/consolidation-preference/setup` | GET,PATCH | Get consolidation preferences |
| `/objects/company-config/contact` | GET,POST | List contacts |
| `/objects/company-config/contact-version` | GET | List contact versions |
| `/objects/company-config/contact-version/{key}` | GET | Get a contact version |
| `/objects/company-config/contact/{key}` | GET,PATCH,DELETE | Get a contact |
| `/objects/company-config/cover-letter-template` | GET,POST | List cover letter templates |
| `/objects/company-config/cover-letter-template/{key}` | GET,PATCH,DELETE | Get a cover letter template |
| `/objects/company-config/department` | GET,POST | List departments |
| `/objects/company-config/department-group` | GET,POST | List department groups |
| `/objects/company-config/department-group-member` | GET | List department group members |
| `/objects/company-config/department-group-member/{key}` | GET | Get a department group member |
| `/objects/company-config/department-group/{key}` | GET,PATCH,DELETE | Get a department group |
| `/objects/company-config/department/{key}` | GET,PATCH,DELETE | Get a department |
| `/objects/company-config/document-sequence` | GET,POST | List document sequences |
| `/objects/company-config/document-sequence-rollover` | GET | List document sequence rollovers |
| `/objects/company-config/document-sequence-rollover/{key}` | GET | Get a document sequence rollover |
| `/objects/company-config/document-sequence/{key}` | GET,PATCH,DELETE | Get a document sequence |
| `/objects/company-config/earning-type` | GET,POST | List earning types |
| `/objects/company-config/earning-type/{key}` | GET,PATCH,DELETE | Get an earning type |
| `/objects/company-config/email-delivery-record` | GET | List email delivery records |
| `/objects/company-config/email-delivery-record/{key}` | GET | Get an email delivery record |
| `/objects/company-config/email-template` | GET,POST | List email templates |
| `/objects/company-config/email-template/{key}` | GET,PATCH,DELETE | Get an email template |
| `/objects/company-config/employee` | GET,POST | List employees |
| `/objects/company-config/employee-bank-file-setup` | GET | List employee bank file setups |
| `/objects/company-config/employee-bank-file-setup/{key}` | GET | Get an employee bank file setup |
| `/objects/company-config/employee-group` | GET,POST | List employee groups |
| `/objects/company-config/employee-group/{key}` | GET,PATCH,DELETE | Get an employee group |
| `/objects/company-config/employee-rate` | GET | List employee rates |
| `/objects/company-config/employee-rate/{key}` | GET,DELETE | Get an employee rate |
| `/objects/company-config/employee-type` | GET,POST | List employee types |
| `/objects/company-config/employee-type/{key}` | GET,PATCH,DELETE | Get an employee type |
| `/objects/company-config/employee/{key}` | GET,PATCH,DELETE | Get an employee |
| `/objects/company-config/entity` | GET,POST | List entities |
| `/objects/company-config/entity/{key}` | GET,PATCH,DELETE | Get an entity |
| `/objects/company-config/exchange-rate` | GET,POST | List exchange rates |
| `/objects/company-config/exchange-rate-line` | GET,POST | List exchange rate lines |
| `/objects/company-config/exchange-rate-line/{key}` | GET,PATCH,DELETE | Get an exchange rate line |
| `/objects/company-config/exchange-rate-type` | GET,POST | List exchange rate types |
| `/objects/company-config/exchange-rate-type/{key}` | GET,PATCH,DELETE | Get an exchange rate type |
| `/objects/company-config/exchange-rate/{key}` | GET,PATCH,DELETE | Get an exchange rate |
| `/objects/company-config/external-authorization` | GET,POST | List external authorizations |
| `/objects/company-config/external-authorization/{key}` | GET,PATCH | Get an external authorization |
| `/objects/company-config/file` | GET | List files |
| `/objects/company-config/file/{key}` | GET,DELETE | Get a file |
| `/objects/company-config/folder` | GET,POST | List folders |
| `/objects/company-config/folder/{key}` | GET,PATCH,DELETE | Get a folder |
| `/objects/company-config/holiday` | GET | List holidays |
| `/objects/company-config/holiday-schedule` | GET,POST | List holiday schedules |
| `/objects/company-config/holiday-schedule/{key}` | GET,PATCH,DELETE | Get a holiday schedule |
| `/objects/company-config/holiday/{key}` | GET | Get a holiday |
| `/objects/company-config/inter-entity-account-mapping` | GET | List inter-entity account mappings |
| `/objects/company-config/inter-entity-account-mapping/{key}` | GET,PATCH | Get an inter-entity account mapping |
| `/objects/company-config/inter-entity-advanced-map` | GET | List inter-entity advanced maps |
| `/objects/company-config/inter-entity-advanced-map/{key}` | GET,DELETE | Get an inter-entity advanced map. |
| `/objects/company-config/inter-entity-basic-map` | GET | List inter-entity basic maps |
| `/objects/company-config/inter-entity-basic-map/{key}` | GET,DELETE | Get an inter-entity basic map |
| `/objects/company-config/location` | GET,POST | List locations |
| `/objects/company-config/location-group` | GET,POST | List location groups |
| `/objects/company-config/location-group-member` | GET | List location group members |
| `/objects/company-config/location-group-member/{key}` | GET | Get a location group member |
| `/objects/company-config/location-group/{key}` | GET,PATCH,DELETE | Get a location group |
| `/objects/company-config/location/{key}` | GET,PATCH,DELETE | Get a location |
| `/objects/company-config/multi-entity-preference/{key}` | GET,PATCH | Get multi-entity preferences |
| `/objects/company-config/order-entry-preference/{key}` | GET,PATCH | Get an Order Entry preference |
| `/objects/company-config/payment-provider-notification` | GET | List payment provider notifications |
| `/objects/company-config/payment-provider-notification/{key}` | GET | Get a payment provider notification |
| `/objects/company-config/permission` | GET | List permissions |
| `/objects/company-config/permission/{key}` | GET | Get a permission |
| `/objects/company-config/purchasing-preference/{key}` | GET,PATCH | Get a Purchasing preference |
| `/objects/company-config/role` | GET,POST | List roles |
| `/objects/company-config/role-permission-assignment` | GET | List role permission assignments |
| `/objects/company-config/role-permission-assignment/{key}` | GET,PATCH | Get a role permission assignment |
| `/objects/company-config/role-user-group-map` | GET | List role user group maps |
| `/objects/company-config/role-user-group-map/{key}` | GET | Get a role user group map |
| `/objects/company-config/role-user-map` | GET | List role user maps |
| `/objects/company-config/role-user-map/{key}` | GET | Get a role user map |
| `/objects/company-config/role/{key}` | GET,PATCH,DELETE | Get a role |
| `/objects/company-config/sandbox` | GET,POST | List sandboxes |
| `/objects/company-config/sandbox/{key}` | GET,PATCH,DELETE | Get a sandbox |
| `/objects/company-config/txn-currency` | GET,POST | List transaction currencies |
| `/objects/company-config/txn-currency/{key}` | GET,PATCH,DELETE | Get a transaction currency |
| `/objects/company-config/user` | GET,POST | List users |
| `/objects/company-config/user-group` | GET,POST | List user groups |
| `/objects/company-config/user-group-member` | GET,POST | List user group members |
| `/objects/company-config/user-group-member/{key}` | GET,DELETE | Get a user group member |
| `/objects/company-config/user-group/{key}` | GET,PATCH,DELETE | Get the details of a user group |
| `/objects/company-config/user/{key}` | GET,PATCH,DELETE | Get a user |

## objects/consolidation

| Path | Methods | Summary |
|---|---|---|
| `/objects/consolidation/adjustment-journal` | GET,POST | List adjustment journals |
| `/objects/consolidation/adjustment-journal/{key}` | GET,PATCH,DELETE | Get an adjustment journal |
| `/objects/consolidation/book` | GET,POST | List consolidation books |
| `/objects/consolidation/book/{key}` | GET,PATCH,DELETE | Get a consolidation book |
| `/objects/consolidation/elimination-account` | GET,POST | List elimination accounts |
| `/objects/consolidation/elimination-account/{key}` | GET,PATCH,DELETE | Get an elimination account |
| `/objects/consolidation/entity` | GET,POST | List consolidation entities |
| `/objects/consolidation/entity/{key}` | GET,PATCH,DELETE | Get a consolidation entity |
| `/objects/consolidation/override-account` | GET,POST | List override accounts |
| `/objects/consolidation/override-account/{key}` | GET,PATCH,DELETE | Get an override account |
| `/objects/consolidation/ownership-entity` | GET | List ownership entities |
| `/objects/consolidation/ownership-entity/{key}` | GET,DELETE | Get an ownership entity |
| `/objects/consolidation/ownership-structure` | GET,POST | List ownership structures |
| `/objects/consolidation/ownership-structure-period` | GET,POST | List ownership structure periods |
| `/objects/consolidation/ownership-structure-period/{key}` | GET,PATCH,DELETE | Get an ownership structure period |
| `/objects/consolidation/ownership-structure/{key}` | GET,PATCH,DELETE | Get an ownership structure |
| `/objects/consolidation/ownership-subsidiary-entity` | GET | List ownership subsidiary entity |
| `/objects/consolidation/ownership-subsidiary-entity/{key}` | GET,DELETE | Get an ownership subsidiary entity |
| `/objects/consolidation/run-status` | GET | List consolidation run statuses |
| `/objects/consolidation/run-status/{key}` | GET | Get a consolidation run-status |
| `/objects/consolidation/time-period` | GET | List time periods |
| `/objects/consolidation/time-period/{key}` | GET | Get a consolidation time period |

## objects/construction

| Path | Methods | Summary |
|---|---|---|
| `/objects/construction/accumulation-type` | GET,POST | List accumulation types |
| `/objects/construction/accumulation-type/{key}` | GET,PATCH,DELETE | Get an accumulation type |
| `/objects/construction/ap-releasable-retainage` | GET | List AP releasable retainage |
| `/objects/construction/ap-releasable-retainage/{key}` | GET | Get an AP releasable retainage |
| `/objects/construction/ap-retainage-release` | GET,POST | List AP retainage releases |
| `/objects/construction/ap-retainage-release-line` | GET | List AP retainage release lines |
| `/objects/construction/ap-retainage-release-line/{key}` | GET | Get an AP retainage release line |
| `/objects/construction/ap-retainage-release/{key}` | GET,PATCH,DELETE | Get an AP retainage release |
| `/objects/construction/ar-releasable-retainage` | GET | List AR releasable retainage |
| `/objects/construction/ar-releasable-retainage/{key}` | GET | Get an AR releasable retainage |
| `/objects/construction/ar-retainage-release` | GET,POST | List AR retainage releases |
| `/objects/construction/ar-retainage-release-line` | GET | List AR retainage release lines |
| `/objects/construction/ar-retainage-release-line/{key}` | GET | Get an AR retainage release line |
| `/objects/construction/ar-retainage-release/{key}` | GET,PATCH,DELETE | Get an AR retainage release |
| `/objects/construction/change-request` | GET,POST | List change requests |
| `/objects/construction/change-request-line` | GET | List change request lines |
| `/objects/construction/change-request-line/{key}` | GET | Get a change request line |
| `/objects/construction/change-request-status` | GET,POST | List change request statuses |
| `/objects/construction/change-request-status/{key}` | GET,PATCH,DELETE | Get a change request status |
| `/objects/construction/change-request-type` | GET,POST | List change request types |
| `/objects/construction/change-request-type/{key}` | GET,PATCH,DELETE | Get a change request type |
| `/objects/construction/change-request/{key}` | GET,PATCH,DELETE | Get a change request |
| `/objects/construction/compliance-definition` | GET,POST | List compliance definitions |
| `/objects/construction/compliance-definition-association` | GET | List compliance definition associations |
| `/objects/construction/compliance-definition-association/{key}` | GET | Get a compliance definition association |
| `/objects/construction/compliance-definition/{key}` | GET,PATCH,DELETE | Get a compliance definition |
| `/objects/construction/compliance-record` | GET,POST | List compliance records |
| `/objects/construction/compliance-record/{key}` | GET,PATCH,DELETE | Get a compliance record |
| `/objects/construction/compliance-type` | GET,POST | List compliance types |
| `/objects/construction/compliance-type/{key}` | GET,PATCH,DELETE | Get a compliance type |
| `/objects/construction/cost-type` | GET,POST | List cost types. |
| `/objects/construction/cost-type-observed-percent-completed` | GET,POST | List observed percent completed |
| `/objects/construction/cost-type-observed-percent-completed/{key}` | GET,PATCH,DELETE | Get a cost type observed percent completed |
| `/objects/construction/cost-type/{key}` | GET,PATCH,DELETE | Get a cost type |
| `/objects/construction/employee-position` | GET,POST | List employee positions |
| `/objects/construction/employee-position/{key}` | GET,PATCH,DELETE | Get an employee position |
| `/objects/construction/labor-class` | GET,POST | List labor classes |
| `/objects/construction/labor-class/{key}` | GET,PATCH,DELETE | Get a labor class |
| `/objects/construction/labor-shift` | GET,POST | List labor shifts |
| `/objects/construction/labor-shift/{key}` | GET,PATCH,DELETE | Get a labor shift |
| `/objects/construction/labor-union` | GET,POST | List labor unions |
| `/objects/construction/labor-union/{key}` | GET,PATCH,DELETE | Get a labor union |
| `/objects/construction/primary-document-accounts-payable-bill` | GET | List primary document AP bills |
| `/objects/construction/primary-document-accounts-payable-bill/{key}` | GET | Get a primary document AP bill |
| `/objects/construction/primary-document-accounts-payable-payment` | GET | List primary document AP payments |
| `/objects/construction/primary-document-accounts-payable-payment/{key}` | GET | Get a primary document AP payment |
| `/objects/construction/primary-document-detail` | GET | List primary document details |
| `/objects/construction/primary-document-detail/{key}` | GET | Get a primary document detail |
| `/objects/construction/primary-document-retainage-release` | GET | List primary document retainage releases |
| `/objects/construction/primary-document-retainage-release/{key}` | GET | Get a primary document retainage release |
| `/objects/construction/primary-document-summary` | GET | List primary document summaries |
| `/objects/construction/primary-document-summary/{key}` | GET | Get a primary document summary |
| `/objects/construction/project-change-order` | GET,POST | List project change orders |
| `/objects/construction/project-change-order/{key}` | GET,PATCH,DELETE | Get a project change order |
| `/objects/construction/project-contract` | GET,POST | List project contracts |
| `/objects/construction/project-contract-billing-invoice-detail` | GET | List project contract billing invoice details |
| `/objects/construction/project-contract-billing-invoice-detail/{key}` | GET | Get a project contract billing invoice detail |
| `/objects/construction/project-contract-billing-invoice-summary` | GET | List Project contract billing invoice summaries |
| `/objects/construction/project-contract-billing-invoice-summary/{key}` | GET | Get a Project contract billing invoice Summary |
| `/objects/construction/project-contract-line` | GET,POST | List project contract lines |
| `/objects/construction/project-contract-line-entry` | GET | List project contract line entries |
| `/objects/construction/project-contract-line-entry/{key}` | GET,DELETE | Get a project contract line entry |
| `/objects/construction/project-contract-line-task-map` | GET,POST | List project contract line task maps |
| `/objects/construction/project-contract-line-task-map/{key}` | GET,DELETE | Get a project contract line task map |
| `/objects/construction/project-contract-line/{key}` | GET,PATCH,DELETE | Get a project contract line |
| `/objects/construction/project-contract-type` | GET,POST | List project contract types |
| `/objects/construction/project-contract-type/{key}` | GET,PATCH,DELETE | Get a project contract type |
| `/objects/construction/project-contract/{key}` | GET,PATCH,DELETE | Get a project contract |
| `/objects/construction/project-estimate` | GET,POST | List project estimates |
| `/objects/construction/project-estimate-line` | GET | List project estimate lines |
| `/objects/construction/project-estimate-line/{key}` | GET | Get a project estimate line |
| `/objects/construction/project-estimate-type` | GET,POST | List project estimate types |
| `/objects/construction/project-estimate-type/{key}` | GET,PATCH,DELETE | Get a project estimate type |
| `/objects/construction/project-estimate/{key}` | GET,PATCH,DELETE | Get a project estimate |
| `/objects/construction/rate-table` | GET,POST | List construction rate tables |
| `/objects/construction/rate-table-accounts-payable-line` | GET | List rate table accounts payable lines |
| `/objects/construction/rate-table-accounts-payable-line/{key}` | GET | Get a rate table accounts payable line |
| `/objects/construction/rate-table-credit-card-line` | GET | List rate table credit card lines |
| `/objects/construction/rate-table-credit-card-line/{key}` | GET | Get a rate table credit card line |
| `/objects/construction/rate-table-employee-expense-line` | GET | List rate table employee expense lines |
| `/objects/construction/rate-table-employee-expense-line/{key}` | GET | Get a rate table employee expense line |
| `/objects/construction/rate-table-journal-line` | GET | List rate table journal lines |
| `/objects/construction/rate-table-journal-line/{key}` | GET | Get a rate table journal line |
| `/objects/construction/rate-table-purchasing-line` | GET | List rate table purchasing lines |
| `/objects/construction/rate-table-purchasing-line/{key}` | GET | Get a rate table purchasing line |
| `/objects/construction/rate-table-timesheet-line` | GET | List rate table timesheet lines |
| `/objects/construction/rate-table-timesheet-line/{key}` | GET | Get a rate table timesheet line |
| `/objects/construction/rate-table/{key}` | GET,PATCH,DELETE | Get a construction rate table |
| `/objects/construction/standard-cost-type` | GET,POST | List standard cost types |
| `/objects/construction/standard-cost-type/{key}` | GET,PATCH,DELETE | Get a standard cost type |
| `/objects/construction/standard-task` | GET,POST | List standard tasks |
| `/objects/construction/standard-task/{key}` | GET,PATCH,DELETE | Get a standard task |
| `/objects/construction/work-order` | GET,POST | List work orders |
| `/objects/construction/work-order-call-type` | GET,POST | List work order call types |
| `/objects/construction/work-order-call-type/{key}` | GET,PATCH,DELETE | Get a work order call type |
| `/objects/construction/work-order-problem-code` | GET,POST | List work order problem codes |
| `/objects/construction/work-order-problem-code/{key}` | GET,PATCH,DELETE | Get a work order problem code |
| `/objects/construction/work-order-state` | GET,POST | List work order states |
| `/objects/construction/work-order-state/{key}` | GET,PATCH,DELETE | Get a work order state |
| `/objects/construction/work-order-type` | GET,POST | List work order types |
| `/objects/construction/work-order-type/{key}` | GET,PATCH,DELETE | Get a work order type |
| `/objects/construction/work-order/{key}` | GET,PATCH,DELETE | Get a work order |

## objects/construction-forecasting

| Path | Methods | Summary |
|---|---|---|
| `/objects/construction-forecasting/wip-forecast-detail` | GET | List WIP forecast details |
| `/objects/construction-forecasting/wip-forecast-detail/{key}` | GET,PATCH | Get a WIP forecast detail |
| `/objects/construction-forecasting/wip-period` | GET,POST | List WIP periods |
| `/objects/construction-forecasting/wip-period/{key}` | GET,PATCH,DELETE | Get a WIP period |
| `/objects/construction-forecasting/wip-project` | GET,POST | List WIP projects |
| `/objects/construction-forecasting/wip-project-manager-forecast` | GET,POST | List WIP project manager forecasts |
| `/objects/construction-forecasting/wip-project-manager-forecast/{key}` | GET,PATCH,DELETE | Get a WIP project manager forecast |
| `/objects/construction-forecasting/wip-project-setting` | GET,POST | List WIP project settings |
| `/objects/construction-forecasting/wip-project-setting/{key}` | GET,PATCH,DELETE | Get a WIP project setting |
| `/objects/construction-forecasting/wip-project/{key}` | GET,PATCH | Get a WIP project |
| `/objects/construction-forecasting/wip-setup` | GET,POST | List WIP setups |
| `/objects/construction-forecasting/wip-setup-account` | GET,POST | List WIP setup accounts |
| `/objects/construction-forecasting/wip-setup-account/{key}` | GET,PATCH,DELETE | Get a WIP setup account |
| `/objects/construction-forecasting/wip-setup/{key}` | GET,PATCH | Get a WIP setup |
| `/objects/construction-forecasting/wip-target-project` | GET | List WIP target projects |
| `/objects/construction-forecasting/wip-target-project/{key}` | GET,PATCH | Get a WIP target project |

## objects/contracts

| Path | Methods | Summary |
|---|---|---|
| `/objects/contracts/billing-price-list` | GET,POST | List billing price lists |
| `/objects/contracts/billing-price-list-entry` | GET,POST | List billing price list entries |
| `/objects/contracts/billing-price-list-entry-line` | GET | List billing price list entry lines |
| `/objects/contracts/billing-price-list-entry-line-tier` | GET,POST | List billing price list entry line tiers |
| `/objects/contracts/billing-price-list-entry-line-tier/{key}` | GET,PATCH,DELETE | Get a billing price list entry line tier |
| `/objects/contracts/billing-price-list-entry-line/{key}` | GET,PATCH,DELETE | Get a billing price list entry line |
| `/objects/contracts/billing-price-list-entry/{key}` | GET,PATCH,DELETE | Get a billing price list entry |
| `/objects/contracts/billing-price-list/{key}` | GET,PATCH,DELETE | Get a billing price list |
| `/objects/contracts/billing-schedule` | GET | List billing schedules |
| `/objects/contracts/billing-schedule-line` | GET | List billing schedule lines |
| `/objects/contracts/billing-schedule-line/{key}` | GET | Get a billing schedule line |
| `/objects/contracts/billing-schedule/{key}` | GET,PATCH | Get a billing schedule |
| `/objects/contracts/billing-template` | GET,POST | List billing templates |
| `/objects/contracts/billing-template-line` | GET | List billing template lines |
| `/objects/contracts/billing-template-line/{key}` | GET | Get a billing template line |
| `/objects/contracts/billing-template/{key}` | GET,PATCH,DELETE | Get a billing template |
| `/objects/contracts/bulk-action-run-summary` | GET | List bulk action run summaries |
| `/objects/contracts/bulk-action-run-summary/{key}` | GET | Get a bulk action run summary |
| `/objects/contracts/compliance-checklist-task` | GET,POST | List compliance checklist tasks |
| `/objects/contracts/compliance-checklist-task/{key}` | GET,PATCH,DELETE | Get a compliance checklist task |
| `/objects/contracts/compliance-note` | GET,POST | List compliance notes |
| `/objects/contracts/compliance-note/{key}` | GET,PATCH,DELETE | Get a compliance note |
| `/objects/contracts/compliance-task` | GET,POST | List compliance tasks |
| `/objects/contracts/compliance-task/{key}` | GET,PATCH,DELETE | Get a compliance task |
| `/objects/contracts/contract` | GET,POST | List contracts |
| `/objects/contracts/contract-group` | GET,POST | List contract groups |
| `/objects/contracts/contract-group-member` | GET | List contract group members |
| `/objects/contracts/contract-group-member/{key}` | GET | Get a contract group member |
| `/objects/contracts/contract-group/{key}` | GET,PATCH,DELETE | Get a contract group |
| `/objects/contracts/contract-line` | GET,POST | List contract lines |
| `/objects/contracts/contract-line/{key}` | GET,PATCH,DELETE | Get a contract line |
| `/objects/contracts/contract-mea-allocation` | GET,POST | List MEA allocations |
| `/objects/contracts/contract-mea-allocation/{key}` | GET | Get an MEA allocation |
| `/objects/contracts/contract-renewal-template` | GET,POST | List contract renewal templates |
| `/objects/contracts/contract-renewal-template/{key}` | GET,PATCH,DELETE | Get a contract renewal template |
| `/objects/contracts/contract-txn-history` | GET | List contract transaction histories |
| `/objects/contracts/contract-txn-history/{key}` | GET | Get a contract transaction history |
| `/objects/contracts/contract-type` | GET,POST | List contract types |
| `/objects/contracts/contract-type/{key}` | GET,PATCH,DELETE | Get a contract type |
| `/objects/contracts/contract-usage` | GET,POST | List contract usage |
| `/objects/contracts/contract-usage/{key}` | GET,PATCH,DELETE | Get a contract usage |
| `/objects/contracts/contract/{key}` | GET,PATCH,DELETE | Get a contract |
| `/objects/contracts/evergreen-template` | GET,POST | List Evergreen templates |
| `/objects/contracts/evergreen-template/{key}` | GET,PATCH,DELETE | Get an evergreen template |
| `/objects/contracts/expense` | GET,POST | List expenses |
| `/objects/contracts/expense-schedule` | GET | List expense schedules |
| `/objects/contracts/expense-schedule-line` | GET | List expense schedule lines |
| `/objects/contracts/expense-schedule-line/{key}` | GET | Get an expense schedule line |
| `/objects/contracts/expense-schedule/{key}` | GET,PATCH | Get an expense schedule |
| `/objects/contracts/expense-template` | GET,POST | List expense templates |
| `/objects/contracts/expense-template-line` | GET | List expense template lines |
| `/objects/contracts/expense-template-line/{key}` | GET | Get an expense template line |
| `/objects/contracts/expense-template/{key}` | GET,PATCH,DELETE | Get an expense template |
| `/objects/contracts/expense/{key}` | GET,PATCH,DELETE | Get an expense |
| `/objects/contracts/historical-schedule-run` | GET | List historical schedule runs |
| `/objects/contracts/historical-schedule-run/{key}` | GET | Get a historical schedule run |
| `/objects/contracts/mea-category` | GET,POST | List MEA fair value categories |
| `/objects/contracts/mea-category/{key}` | GET,PATCH,DELETE | Get an MEA category |
| `/objects/contracts/mea-price-list` | GET,POST | List MEA price lists |
| `/objects/contracts/mea-price-list-entry` | GET,POST | List MEA price list entries |
| `/objects/contracts/mea-price-list-entry-line` | GET | List MEA price list entry lines |
| `/objects/contracts/mea-price-list-entry-line/{key}` | GET,PATCH,DELETE | Get an MEA price list entry line |
| `/objects/contracts/mea-price-list-entry/{key}` | GET,PATCH,DELETE | Get an MEA price list entry |
| `/objects/contracts/mea-price-list/{key}` | GET,PATCH,DELETE | Get an MEA price list |
| `/objects/contracts/revenue-schedule` | GET | List revenue schedules |
| `/objects/contracts/revenue-schedule-line` | GET | List revenue schedule lines |
| `/objects/contracts/revenue-schedule-line/{key}` | GET | Get a revenue schedule line |
| `/objects/contracts/revenue-schedule/{key}` | GET,PATCH | Get a revenue schedule |
| `/objects/contracts/revenue-template` | GET,POST | List revenue templates |
| `/objects/contracts/revenue-template/{key}` | GET,PATCH,DELETE | Get a revenue template |

## objects/core

| Path | Methods | Summary |
|---|---|---|
| `/objects/core/operation` | GET,POST | List operations |
| `/objects/core/operation/{key}` | GET,PATCH,DELETE | Get an operation |
| `/objects/core/schedule` | GET,POST | List schedules |
| `/objects/core/schedule/{key}` | GET,PATCH,DELETE | Get a schedule |
| `/objects/core/scheduled-operation` | GET,POST | List scheduled operations |
| `/objects/core/scheduled-operation/{key}` | GET,PATCH,DELETE | Get a scheduled operation |
| `/objects/core/system-view` | GET | Get a system view |
| `/objects/core/txn-definition` | GET,POST | List transaction definitions |
| `/objects/core/txn-definition/{key}` | GET,PATCH,DELETE | Get a transaction definition |
| `/objects/core/user-view` | GET,POST | List user views |
| `/objects/core/user-view/{key}` | GET,PATCH,DELETE | Get a user view |

## objects/expenses

| Path | Methods | Summary |
|---|---|---|
| `/objects/expenses/electronic-receipt` | GET,POST | List electronic receipts |
| `/objects/expenses/electronic-receipt-line` | GET | List electronic receipt lines |
| `/objects/expenses/electronic-receipt-line/{key}` | GET | Get an electronic receipt line |
| `/objects/expenses/electronic-receipt/{key}` | GET,PATCH,DELETE | Get an electronic receipt |
| `/objects/expenses/employee-expense` | GET,POST | List employee expenses |
| `/objects/expenses/employee-expense-adjustment` | GET,POST | List employee expense adjustments |
| `/objects/expenses/employee-expense-adjustment-line` | GET,POST | List employee expense adjustment lines |
| `/objects/expenses/employee-expense-adjustment-line/{key}` | GET,PATCH,DELETE | Get an employee expense adjustment line |
| `/objects/expenses/employee-expense-adjustment/{key}` | GET,PATCH,DELETE | Get an employee expense adjustment |
| `/objects/expenses/employee-expense-approval-record` | GET | List employee expense approval records |
| `/objects/expenses/employee-expense-approval-record/{key}` | GET | Get an employee expense approval record |
| `/objects/expenses/employee-expense-line` | GET,POST | List employee expense lines |
| `/objects/expenses/employee-expense-line/{key}` | GET,PATCH,DELETE | Get an employee expense line |
| `/objects/expenses/employee-expense-payment-type` | GET,POST | List employee expense payment types |
| `/objects/expenses/employee-expense-payment-type/{key}` | GET,PATCH,DELETE | Get an employee expense payment type |
| `/objects/expenses/employee-expense-summary` | GET,POST | List employee expense summaries |
| `/objects/expenses/employee-expense-summary/{key}` | GET,PATCH,DELETE | Get an employee expense summary |
| `/objects/expenses/employee-expense-type` | GET,POST | List employee expense types |
| `/objects/expenses/employee-expense-type/{key}` | GET,PATCH,DELETE | Get an employee expense type |
| `/objects/expenses/employee-expense/{key}` | GET,PATCH,DELETE | Get an employee expense |
| `/objects/expenses/expense-to-approve` | GET | List employee expenses to approve |
| `/objects/expenses/expense-to-approve-line` | GET | List employee expense lines to approve |
| `/objects/expenses/expense-to-approve-line/{key}` | GET | Get an approve employee expense line |
| `/objects/expenses/expense-to-approve/{key}` | GET | Get an employee expense to approve |
| `/objects/expenses/unit-rate` | GET | List unit rates |
| `/objects/expenses/unit-rate/{key}` | GET | Get a unit rate |

## objects/fixed-assets

| Path | Methods | Summary |
|---|---|---|
| `/objects/fixed-assets/asset` | GET,POST | List assets |
| `/objects/fixed-assets/asset-classification` | GET,POST | List asset classifications |
| `/objects/fixed-assets/asset-classification/{key}` | GET,PATCH,DELETE | Get an asset classification |
| `/objects/fixed-assets/asset-depreciation-rule` | GET,POST | List asset depreciation rules |
| `/objects/fixed-assets/asset-depreciation-rule/{key}` | GET,PATCH,DELETE | Get an asset depreciation rule |
| `/objects/fixed-assets/asset/{key}` | GET,PATCH,DELETE | Get an asset |
| `/objects/fixed-assets/classification-depreciation-rule` | GET,POST | List classification depreciation rules |
| `/objects/fixed-assets/classification-depreciation-rule/{key}` | GET,PATCH,DELETE | Get a classification depreciation rule |
| `/objects/fixed-assets/depreciation-method` | GET | List depreciation methods |
| `/objects/fixed-assets/depreciation-method/{key}` | GET | Get a depreciation method |
| `/objects/fixed-assets/depreciation-schedule` | GET | List depreciation schedules |
| `/objects/fixed-assets/depreciation-schedule-entry` | GET | List depreciation schedule entries |
| `/objects/fixed-assets/depreciation-schedule-entry/{key}` | GET | Get a depreciation schedule entry |
| `/objects/fixed-assets/depreciation-schedule/{key}` | GET | Get a depreciation schedule |
| `/objects/fixed-assets/disposal` | GET | List disposals |
| `/objects/fixed-assets/disposal-depreciation-schedule-map` | GET | List disposal depreciation schedule maps |
| `/objects/fixed-assets/disposal-depreciation-schedule-map/{key}` | GET | Get a disposal depreciation schedule map |
| `/objects/fixed-assets/disposal/{key}` | GET,DELETE | Get a disposal |
| `/objects/fixed-assets/setup` | GET,POST | List setups |
| `/objects/fixed-assets/setup-posting-rule` | GET,POST | List setup posting rules |
| `/objects/fixed-assets/setup-posting-rule/{key}` | GET,PATCH,DELETE | Get a setup posting rule |
| `/objects/fixed-assets/setup/{key}` | GET,PATCH,DELETE | Get a setup |
| `/objects/fixed-assets/transfer-history` | GET,POST | List transfer histories |
| `/objects/fixed-assets/transfer-history/{key}` | GET,PATCH,DELETE | Get a transfer history |
| `/objects/fixed-assets/transfer-journal-entry-map` | GET | List transfer journal entry maps |
| `/objects/fixed-assets/transfer-journal-entry-map/{key}` | GET | Get a transfer journal entry map |

## objects/general-ledger

| Path | Methods | Summary |
|---|---|---|
| `/objects/general-ledger/account` | GET,POST | List accounts |
| `/objects/general-ledger/account-allocation` | GET,POST | List account allocations |
| `/objects/general-ledger/account-allocation-basis` | GET | List account allocation basis objects |
| `/objects/general-ledger/account-allocation-basis/{key}` | GET,PATCH | Get an account allocation basis |
| `/objects/general-ledger/account-allocation-group` | GET,POST | List account allocation groups |
| `/objects/general-ledger/account-allocation-group-member` | GET | List account allocation group members |
| `/objects/general-ledger/account-allocation-group-member/{key}` | GET | Get an account allocation group member |
| `/objects/general-ledger/account-allocation-group/{key}` | GET,PATCH,DELETE | Get an account allocation group |
| `/objects/general-ledger/account-allocation-reverse` | GET | List account allocation reversals |
| `/objects/general-ledger/account-allocation-reverse/{key}` | GET,PATCH | Get an account allocation reversal |
| `/objects/general-ledger/account-allocation-run` | GET,POST | List account allocation runs |
| `/objects/general-ledger/account-allocation-run/{key}` | GET,DELETE | Get an account allocation run |
| `/objects/general-ledger/account-allocation-source` | GET | List account allocation sources |
| `/objects/general-ledger/account-allocation-source/{key}` | GET,PATCH | Get an account allocation source |
| `/objects/general-ledger/account-allocation-target` | GET | List account allocation targets |
| `/objects/general-ledger/account-allocation-target/{key}` | GET,PATCH | Get an account allocation target |
| `/objects/general-ledger/account-allocation/{key}` | GET,PATCH,DELETE | Get an account allocation |
| `/objects/general-ledger/account-category` | GET | List account categories |
| `/objects/general-ledger/account-category/{key}` | GET | Get an account category |
| `/objects/general-ledger/account-group` | GET,POST | List account groups |
| `/objects/general-ledger/account-group-category-member` | GET | List account group category members |
| `/objects/general-ledger/account-group-category-member/{key}` | GET | Get an account group category member |
| `/objects/general-ledger/account-group-computation` | GET | List computation account groups |
| `/objects/general-ledger/account-group-computation/{key}` | GET | Get a computation account group |
| `/objects/general-ledger/account-group-map` | GET | List account group maps |
| `/objects/general-ledger/account-group-map/{key}` | GET | Get an account group map |
| `/objects/general-ledger/account-group-member` | GET | List account group members |
| `/objects/general-ledger/account-group-member/{key}` | GET | Get an account group member |
| `/objects/general-ledger/account-group-purpose` | GET,POST | List account group purposes |
| `/objects/general-ledger/account-group-purpose/{key}` | GET,PATCH,DELETE | Get an account group purpose |
| `/objects/general-ledger/account-group/{key}` | GET,PATCH,DELETE | Get an account group |
| `/objects/general-ledger/account-name-entity-map` | GET,POST | List account name entity maps |
| `/objects/general-ledger/account-name-entity-map/{key}` | GET,PATCH,DELETE | Get an account name entity map |
| `/objects/general-ledger/account-range` | GET | List account ranges |
| `/objects/general-ledger/account-range/{key}` | GET | Get an account range |
| `/objects/general-ledger/account/{key}` | GET,PATCH,DELETE | Get an account |
| `/objects/general-ledger/accounting-sequence` | GET,POST | List accounting sequences |
| `/objects/general-ledger/accounting-sequence-line` | GET,POST | List accounting sequence lines |
| `/objects/general-ledger/accounting-sequence-line/{key}` | GET,PATCH,DELETE | Get an accounting sequence line |
| `/objects/general-ledger/accounting-sequence/{key}` | GET,PATCH,DELETE | Get an accounting sequence |
| `/objects/general-ledger/adjustment-journal` | GET,POST | List adjustment journals |
| `/objects/general-ledger/adjustment-journal/{key}` | GET,PATCH,DELETE | Get an adjustment journal |
| `/objects/general-ledger/budget` | GET,POST | List budgets |
| `/objects/general-ledger/budget-detail` | GET | List budget details |
| `/objects/general-ledger/budget-detail/{key}` | GET | Get budget details |
| `/objects/general-ledger/budget/{key}` | GET,PATCH,DELETE | Get a budget |
| `/objects/general-ledger/financial-graph` | GET | List financial graphs |
| `/objects/general-ledger/financial-graph/{key}` | GET,DELETE | Get a financial graph |
| `/objects/general-ledger/gaap-adjustment-journal` | GET,POST | List GAAP adjustment journals |
| `/objects/general-ledger/gaap-adjustment-journal/{key}` | GET,PATCH,DELETE | Get GAAP adjustment journal |
| `/objects/general-ledger/journal` | GET,POST | List journals |
| `/objects/general-ledger/journal-entry` | GET,POST | List journal entries |
| `/objects/general-ledger/journal-entry-line` | GET | List journal entry lines |
| `/objects/general-ledger/journal-entry-line/{key}` | GET,DELETE | Get a journal entry line |
| `/objects/general-ledger/journal-entry-tax-entry` | GET | List journal entry tax entries |
| `/objects/general-ledger/journal-entry-tax-entry/{key}` | GET | Get a journal entry tax entry |
| `/objects/general-ledger/journal-entry-txn-template` | GET,POST | List journal entry transaction templates |
| `/objects/general-ledger/journal-entry-txn-template-line` | GET | List journal entry transaction template lines |
| `/objects/general-ledger/journal-entry-txn-template-line/{key}` | GET,DELETE | Get a journal entry transaction template line |
| `/objects/general-ledger/journal-entry-txn-template/{key}` | GET,PATCH,DELETE | Get a journal entry transaction template |
| `/objects/general-ledger/journal-entry/{key}` | GET,PATCH,DELETE | Get journal entry |
| `/objects/general-ledger/journal/{key}` | GET,PATCH,DELETE | Get a journal |
| `/objects/general-ledger/recurring-account-allocation` | GET,POST | List recurring account allocations |
| `/objects/general-ledger/recurring-account-allocation/{key}` | GET,PATCH,DELETE | Get a recurring account allocation |
| `/objects/general-ledger/report-audience` | GET,POST | List report audiences |
| `/objects/general-ledger/report-audience/{key}` | GET,PATCH,DELETE | Get a report audience |
| `/objects/general-ledger/report-type` | GET,POST | List report types |
| `/objects/general-ledger/report-type/{key}` | GET,PATCH,DELETE | Get a report type |
| `/objects/general-ledger/reporting-account` | GET | List reporting accounts |
| `/objects/general-ledger/reporting-account-map` | GET | List reporting account maps |
| `/objects/general-ledger/reporting-account-map/{key}` | GET | Get a reporting account map |
| `/objects/general-ledger/reporting-account-set` | GET,POST | List reporting account sets |
| `/objects/general-ledger/reporting-account-set-permission` | GET | List reporting account set permissions |
| `/objects/general-ledger/reporting-account-set-permission/{key}` | GET,DELETE | Get a reporting account set permission |
| `/objects/general-ledger/reporting-account-set/{key}` | GET,PATCH,DELETE | Get a reporting account set |
| `/objects/general-ledger/reporting-account/{key}` | GET,DELETE | Get a reporting account |
| `/objects/general-ledger/reporting-category` | GET | List reporting categories |
| `/objects/general-ledger/reporting-category/{key}` | GET | Get a reporting category |
| `/objects/general-ledger/reporting-period` | GET,POST | List reporting periods |
| `/objects/general-ledger/reporting-period/{key}` | GET,PATCH,DELETE | Get a reporting period |
| `/objects/general-ledger/statistical-account` | GET,POST | List statistical accounts |
| `/objects/general-ledger/statistical-account/{key}` | GET,PATCH,DELETE | Get a statistical account |
| `/objects/general-ledger/statistical-adjustment-journal` | GET,POST | List statistical adjustment journals |
| `/objects/general-ledger/statistical-adjustment-journal/{key}` | GET,PATCH,DELETE | Get a statistical adjustment journal |
| `/objects/general-ledger/statistical-journal` | GET,POST | List statistical journals |
| `/objects/general-ledger/statistical-journal-entry` | GET,POST | List statistical journal entries |
| `/objects/general-ledger/statistical-journal-entry-line` | GET | List statistical journal entry lines |
| `/objects/general-ledger/statistical-journal-entry-line/{key}` | GET | Get a statistical journal entry line item |
| `/objects/general-ledger/statistical-journal-entry/{key}` | GET,PATCH,DELETE | Get a statistical journal entry |
| `/objects/general-ledger/statistical-journal/{key}` | GET,PATCH,DELETE | Get a statistical Journal |
| `/objects/general-ledger/tax-adjustment-journal` | GET,POST | List tax adjustment journals |
| `/objects/general-ledger/tax-adjustment-journal/{key}` | GET,PATCH,DELETE | Get a tax adjustment journal |
| `/objects/general-ledger/txn-allocation-template` | GET,POST | List transaction allocation templates |
| `/objects/general-ledger/txn-allocation-template-line` | GET | List transaction allocation template lines |
| `/objects/general-ledger/txn-allocation-template-line/{key}` | GET | Get a transaction allocation template line |
| `/objects/general-ledger/txn-allocation-template/{key}` | GET,PATCH,DELETE | Get a transaction allocation template |
| `/objects/general-ledger/user-defined-book` | GET,POST | List user-defined books |
| `/objects/general-ledger/user-defined-book/{key}` | GET,PATCH,DELETE | Get a user-defined book |
| `/objects/general-ledger/user-defined-journal` | GET,POST | List user-defined journals |
| `/objects/general-ledger/user-defined-journal/{key}` | GET,PATCH,DELETE | Get a user-defined journal |

## objects/inventory-control

| Path | Methods | Summary |
|---|---|---|
| `/objects/inventory-control/aisle` | GET,POST | List aisles |
| `/objects/inventory-control/aisle/{key}` | GET,PATCH,DELETE | Get an aisle |
| `/objects/inventory-control/bin` | GET,POST | List bins |
| `/objects/inventory-control/bin-face` | GET,POST | List bin faces |
| `/objects/inventory-control/bin-face/{key}` | GET,PATCH,DELETE | Get a bin face |
| `/objects/inventory-control/bin-size` | GET,POST | List all bin sizes |
| `/objects/inventory-control/bin-size/{key}` | GET,PATCH,DELETE | Get a bin size |
| `/objects/inventory-control/bin/{key}` | GET,PATCH,DELETE | Get a bin |
| `/objects/inventory-control/cycle` | GET,POST | List inventory cycles |
| `/objects/inventory-control/cycle-count` | GET,POST | List inventory control cycle counts |
| `/objects/inventory-control/cycle-count-line` | GET | List inventory control cycle count lines |
| `/objects/inventory-control/cycle-count-line/{key}` | GET,DELETE | Get an inventory control cycle count line |
| `/objects/inventory-control/cycle-count/{key}` | GET,PATCH,DELETE | Get an inventory control cycle count |
| `/objects/inventory-control/cycle/{key}` | GET,PATCH,DELETE | Get an inventory cycle |
| `/objects/inventory-control/document` | GET | List inventory documents |
| `/objects/inventory-control/document-history` | GET | List inventory document histories |
| `/objects/inventory-control/document-history/{key}` | GET | Get an inventory document history |
| `/objects/inventory-control/document-line` | GET | List inventory document lines |
| `/objects/inventory-control/document-line-detail` | GET | List inventory document line details |
| `/objects/inventory-control/document-line-detail/{key}` | GET | Get an inventory document line detail object |
| `/objects/inventory-control/document-line-supplies-detail` | GET | List document line supplies details |
| `/objects/inventory-control/document-line-supplies-detail/{key}` | GET | Get a document line supplies detail |
| `/objects/inventory-control/document-line/{key}` | GET | Get an inventory document line |
| `/objects/inventory-control/document-line::{documentName}` | GET | List lines for named inventory documents |
| `/objects/inventory-control/document-line::{documentName}/{key}` | GET | Get a line in a named inventory document |
| `/objects/inventory-control/document-subtotal` | GET | List inventory document subtotals |
| `/objects/inventory-control/document-subtotal/{key}` | GET | Get an inventory document subtotal |
| `/objects/inventory-control/document/{key}` | GET | Get an inventory document |
| `/objects/inventory-control/document::{documentName}` | GET,POST | List named inventory documents |
| `/objects/inventory-control/document::{documentName}/{key}` | GET,PATCH,DELETE | Get a named inventory document |
| `/objects/inventory-control/item` | GET,POST | List items |
| `/objects/inventory-control/item-cross-reference` | GET,POST | List item cross references |
| `/objects/inventory-control/item-cross-reference/{key}` | GET,PATCH,DELETE | Get an item cross reference |
| `/objects/inventory-control/item-gl-group` | GET,POST | List item GL groups |
| `/objects/inventory-control/item-gl-group/{key}` | GET,PATCH,DELETE | Get an item GL group |
| `/objects/inventory-control/item-group` | GET,POST | List item group objects |
| `/objects/inventory-control/item-group/{key}` | GET,PATCH,DELETE | Get an item group |
| `/objects/inventory-control/item-landed-cost` | GET | List item landed costs |
| `/objects/inventory-control/item-landed-cost/{key}` | GET | Get an item landed cost |
| `/objects/inventory-control/item-vendor` | GET | List item vendors |
| `/objects/inventory-control/item-vendor/{key}` | GET | Get an item vendor |
| `/objects/inventory-control/item-warehouse-available-inventory` | GET | List item warehouse available inventories |
| `/objects/inventory-control/item-warehouse-available-inventory/{key}` | GET | Get an item warehouse available inventory object |
| `/objects/inventory-control/item-warehouse-inventory` | GET,POST | List item warehouse inventory information objects |
| `/objects/inventory-control/item-warehouse-inventory/{key}` | GET,PATCH,DELETE | Get item warehouse inventory information |
| `/objects/inventory-control/item-warehouse-standard-cost` | GET,POST | List item warehouse standard cost objects |
| `/objects/inventory-control/item-warehouse-standard-cost/{key}` | GET,PATCH,DELETE | Get an item warehouse standard cost object |
| `/objects/inventory-control/item-warehouse-vendor` | GET,POST | List item warehouse vendors |
| `/objects/inventory-control/item-warehouse-vendor/{key}` | GET,PATCH,DELETE | Get an item warehouse vendor |
| `/objects/inventory-control/item/{key}` | GET,PATCH,DELETE | Get an item |
| `/objects/inventory-control/kit-component` | GET,POST | List kit components |
| `/objects/inventory-control/kit-component/{key}` | GET,PATCH,DELETE | Get a kit component |
| `/objects/inventory-control/landed-cost-category` | GET,POST | List landed cost categories |
| `/objects/inventory-control/landed-cost-category/{key}` | GET,PATCH,DELETE | Get a landed cost category |
| `/objects/inventory-control/lot-category` | GET,POST | List lot categories |
| `/objects/inventory-control/lot-category/{key}` | GET,PATCH,DELETE | Get a lot category |
| `/objects/inventory-control/posting-summary` | GET | List posting summaries |
| `/objects/inventory-control/posting-summary/{key}` | GET | Get a posting summary |
| `/objects/inventory-control/price-list` | GET,POST | List price lists |
| `/objects/inventory-control/price-list-entry` | GET,POST | List price list entries |
| `/objects/inventory-control/price-list-entry/{key}` | GET,PATCH,DELETE | Get a price list entry |
| `/objects/inventory-control/price-list/{key}` | GET,PATCH,DELETE | Get a price list |
| `/objects/inventory-control/product-line` | GET,POST | List product lines |
| `/objects/inventory-control/product-line/{key}` | GET,PATCH,DELETE | Get a product line |
| `/objects/inventory-control/replenishment-forecast` | GET,POST | List replenishment forecasts |
| `/objects/inventory-control/replenishment-forecast-line` | GET | List replenishment forecast lines |
| `/objects/inventory-control/replenishment-forecast-line/{key}` | GET,DELETE | Get a replenishment forecast line |
| `/objects/inventory-control/replenishment-forecast/{key}` | GET,PATCH,DELETE | Get a replenishment forecast |
| `/objects/inventory-control/replenishment-run` | GET | List replenishment runs |
| `/objects/inventory-control/replenishment-run-line` | GET | List replenishment run lines |
| `/objects/inventory-control/replenishment-run-line/{key}` | GET | Get a replenishment run line |
| `/objects/inventory-control/replenishment-run/{key}` | GET | Get a replenishment run |
| `/objects/inventory-control/row` | GET,POST | List rows |
| `/objects/inventory-control/row/{key}` | GET,PATCH,DELETE | Get a row |
| `/objects/inventory-control/serial-mask` | GET,POST | List serial masks |
| `/objects/inventory-control/serial-mask/{key}` | GET,PATCH,DELETE | Get a serial mask |
| `/objects/inventory-control/stockable-kit-document` | GET,POST | List stockable kit documents |
| `/objects/inventory-control/stockable-kit-document-line` | GET | List stockable kit document lines |
| `/objects/inventory-control/stockable-kit-document-line/{key}` | GET | Get a stockable kit document line |
| `/objects/inventory-control/stockable-kit-document/{key}` | GET,PATCH,DELETE | Get a stockable kit document |
| `/objects/inventory-control/supplies-document` | GET | List supplies documents |
| `/objects/inventory-control/supplies-document-detail` | GET | List supplies document details |
| `/objects/inventory-control/supplies-document-detail/{key}` | GET | Get a supplies document detail |
| `/objects/inventory-control/supplies-document/{key}` | GET | Get a supplies document |
| `/objects/inventory-control/total` | GET,POST | List inventory totals |
| `/objects/inventory-control/total/{key}` | GET,PATCH,DELETE | Get an inventory total |
| `/objects/inventory-control/txn-definition` | GET,POST | List inventory transaction definitions |
| `/objects/inventory-control/txn-definition-cogs-gl-detail` | GET,POST | List inventory transaction definition COGS GL details |
| `/objects/inventory-control/txn-definition-cogs-gl-detail/{key}` | GET,PATCH,DELETE | Get an inventory transaction definition COGS GL detail |
| `/objects/inventory-control/txn-definition-entity-detail` | GET,POST | List inventory transaction definition entity details |
| `/objects/inventory-control/txn-definition-entity-detail/{key}` | GET,PATCH,DELETE | Get an inventory transaction definition entity detail |
| `/objects/inventory-control/txn-definition-source` | GET,POST | List inventory transaction definition sources |
| `/objects/inventory-control/txn-definition-source/{key}` | GET,PATCH,DELETE | Get an inventory transaction definition source |
| `/objects/inventory-control/txn-definition-subtotal-detail` | GET,POST | List inventory transaction definition subtotal details |
| `/objects/inventory-control/txn-definition-subtotal-detail/{key}` | GET,PATCH,DELETE | Get an inventory transaction definition subtotal detail |
| `/objects/inventory-control/txn-definition-total-detail` | GET,POST | List inventory transaction definition total details |
| `/objects/inventory-control/txn-definition-total-detail/{key}` | GET,PATCH,DELETE | Get an inventory transaction definition total detail |
| `/objects/inventory-control/txn-definition/{key}` | GET,PATCH,DELETE | Get an inventory transaction definition |
| `/objects/inventory-control/unit-of-measure` | GET,POST | List unit of measure objects |
| `/objects/inventory-control/unit-of-measure-group` | GET,POST | List  all unit of measure groups |
| `/objects/inventory-control/unit-of-measure-group/{key}` | GET,PATCH,DELETE | Get a unit of measure group |
| `/objects/inventory-control/unit-of-measure/{key}` | GET,PATCH,DELETE | Get a unit of measure |
| `/objects/inventory-control/valuation-maintenance` | GET,POST | List valuation maintenance objects |
| `/objects/inventory-control/valuation-maintenance/{key}` | GET,DELETE | Get a valuation maintenance object |
| `/objects/inventory-control/warehouse` | GET,POST | List warehouses |
| `/objects/inventory-control/warehouse-group` | GET,POST | List warehouse groups |
| `/objects/inventory-control/warehouse-group/{key}` | GET,PATCH,DELETE | Get a warehouse group |
| `/objects/inventory-control/warehouse-transfer` | GET,POST | List warehouse transfers |
| `/objects/inventory-control/warehouse-transfer-line` | GET | List warehouse transfer lines |
| `/objects/inventory-control/warehouse-transfer-line/{key}` | GET | Get a warehouse transfer line |
| `/objects/inventory-control/warehouse-transfer/{key}` | GET,PATCH,DELETE | Get a warehouse transfer |
| `/objects/inventory-control/warehouse/{key}` | GET,PATCH,DELETE | Get a warehouse |
| `/objects/inventory-control/zone` | GET,POST | List zones |
| `/objects/inventory-control/zone/{key}` | GET,PATCH,DELETE | Get a zone |

## objects/order-entry

| Path | Methods | Summary |
|---|---|---|
| `/objects/order-entry/customer-gl-group` | GET,POST | List customer GL groups |
| `/objects/order-entry/customer-gl-group/{key}` | GET,PATCH,DELETE | Get a customer GL group |
| `/objects/order-entry/document` | GET | List Order Entry documents |
| `/objects/order-entry/document-configuration-preference` | GET | List document configuration preferences |
| `/objects/order-entry/document-configuration-preference/{key}` | GET,PATCH | Get a document configuration preference |
| `/objects/order-entry/document-history` | GET | List document histories |
| `/objects/order-entry/document-history/{key}` | GET | Get a document history |
| `/objects/order-entry/document-line` | GET | List document lines |
| `/objects/order-entry/document-line-detail` | GET | List document line detail objects |
| `/objects/order-entry/document-line-detail/{key}` | GET | Get a document line detail object |
| `/objects/order-entry/document-line-subtotal` | GET | List document line subtotals |
| `/objects/order-entry/document-line-subtotal/{key}` | GET | Get a document line subtotal |
| `/objects/order-entry/document-line/{key}` | GET | Get a document line |
| `/objects/order-entry/document-line::{documentName}` | GET,POST | List lines for named documents |
| `/objects/order-entry/document-line::{documentName}/{key}` | GET,PATCH,DELETE | Get a line in a named document |
| `/objects/order-entry/document-subtotal` | GET | List document subtotals |
| `/objects/order-entry/document-subtotal/{key}` | GET | Get a document subtotal |
| `/objects/order-entry/document/{key}` | GET | Get an Order Entry document |
| `/objects/order-entry/document::{documentName}` | GET,POST | List named Order Entry documents |
| `/objects/order-entry/document::{documentName}/{key}` | GET,PATCH,DELETE | Get a named Order Entry document |
| `/objects/order-entry/price-list` | GET,POST | List price lists |
| `/objects/order-entry/price-list-entry` | GET,POST | List price list entries |
| `/objects/order-entry/price-list-entry/{key}` | GET,PATCH,DELETE | Get a price list entry |
| `/objects/order-entry/price-list/{key}` | GET,PATCH,DELETE | Get a price list |
| `/objects/order-entry/price-schedule` | GET,POST | List price schedules |
| `/objects/order-entry/price-schedule/{key}` | GET,PATCH,DELETE | Get a price schedule |
| `/objects/order-entry/recurring-document` | GET | List recurring documents |
| `/objects/order-entry/recurring-document-line` | GET,POST | List recurring document lines |
| `/objects/order-entry/recurring-document-line/{key}` | GET,DELETE | Get a recurring document line |
| `/objects/order-entry/recurring-document-subtotal` | GET | List recurring document subtotals |
| `/objects/order-entry/recurring-document-subtotal/{key}` | GET | Get a recurring document subtotal |
| `/objects/order-entry/recurring-document/{key}` | GET | Get a recurring document |
| `/objects/order-entry/recurring-document::{documentName}` | GET,POST | List named recurring documents |
| `/objects/order-entry/recurring-document::{documentName}/{key}` | GET,PATCH,DELETE | Get a named recurring document |
| `/objects/order-entry/recurring-schedule` | GET,POST | List recurring schedule |
| `/objects/order-entry/recurring-schedule/{key}` | GET,PATCH,DELETE | Get a recurring schedule |
| `/objects/order-entry/renewal-template` | GET,POST | List renewal templates |
| `/objects/order-entry/renewal-template/{key}` | GET,PATCH,DELETE | Get a renewal template |
| `/objects/order-entry/subtotal-template` | GET,POST | List subtotal templates |
| `/objects/order-entry/subtotal-template-line` | GET,POST | List subtotal template lines |
| `/objects/order-entry/subtotal-template-line/{key}` | GET,PATCH,DELETE | Get a subtotal template line |
| `/objects/order-entry/subtotal-template/{key}` | GET,PATCH,DELETE | Get a subtotal template |
| `/objects/order-entry/txn-buy-to-order-preference` | GET | List transaction buy to order preferences |
| `/objects/order-entry/txn-buy-to-order-preference/{key}` | GET,PATCH,DELETE | Get a transaction buy to order preference |
| `/objects/order-entry/txn-definition` | GET,POST | List transaction definitions |
| `/objects/order-entry/txn-definition-additional-gl-detail` | GET | List additional GL detail objects |
| `/objects/order-entry/txn-definition-additional-gl-detail/{key}` | GET,PATCH,DELETE | Get an additional GL detail object |
| `/objects/order-entry/txn-definition-ar-direct-gl-detail` | GET | List Accounts Receivable or direct GL account detail objects |
| `/objects/order-entry/txn-definition-ar-direct-gl-detail/{key}` | GET,PATCH,DELETE | Get an Accounts Receivable or direct GL account detail object |
| `/objects/order-entry/txn-definition-cogs-gl-detail` | GET | List transaction definition COGS detail objects |
| `/objects/order-entry/txn-definition-cogs-gl-detail/{key}` | GET,PATCH,DELETE | Get a transaction definition COGS detail object |
| `/objects/order-entry/txn-definition-entity-setting-detail` | GET,POST | List transaction definition entity detail objects |
| `/objects/order-entry/txn-definition-entity-setting-detail/{key}` | GET,PATCH,DELETE | Get a transaction definition entity detail object |
| `/objects/order-entry/txn-definition-inventory-total-detail` | GET,POST | List transaction definition inventory total detail objects |
| `/objects/order-entry/txn-definition-inventory-total-detail/{key}` | GET,PATCH,DELETE | Get a transaction definition inventory total detail object |
| `/objects/order-entry/txn-definition-source-document-detail` | GET,POST | List transaction definition source document detail objects |
| `/objects/order-entry/txn-definition-source-document-detail/{key}` | GET,PATCH,DELETE | Get a transaction definition source document detail object |
| `/objects/order-entry/txn-definition-subtotal-detail` | GET,POST | List transaction definition subtotal detail objects |
| `/objects/order-entry/txn-definition-subtotal-detail/{key}` | GET,PATCH,DELETE | Get a transaction definition subtotal detail object |
| `/objects/order-entry/txn-definition/{key}` | GET,PATCH,DELETE | Get a transaction definition |
| `/objects/order-entry/txn-drop-ship-preference` | GET | List transaction drop ship preferences |
| `/objects/order-entry/txn-drop-ship-preference/{key}` | GET,PATCH,DELETE | Get a transaction drop ship preference |

## objects/projects

| Path | Methods | Summary |
|---|---|---|
| `/objects/projects/employee-out-of-office` | GET,POST | List employee out of office schedules |
| `/objects/projects/employee-out-of-office-line` | GET | List employee out of office lines |
| `/objects/projects/employee-out-of-office-line/{key}` | GET | Get an employee out of office line |
| `/objects/projects/employee-out-of-office/{key}` | GET,PATCH,DELETE | Get an employee out of office |
| `/objects/projects/invoice-run` | GET | List invoice runs |
| `/objects/projects/invoice-run/{key}` | GET | Get an invoice run |
| `/objects/projects/position-skill` | GET,POST | List position skills |
| `/objects/projects/position-skill/{key}` | GET,PATCH,DELETE | Get a position skill |
| `/objects/projects/project` | GET,POST | List projects |
| `/objects/projects/project-billing-template` | GET,POST | List billing templates |
| `/objects/projects/project-billing-template-milestone` | GET | List billing template milestones |
| `/objects/projects/project-billing-template-milestone/{key}` | GET | Get a Project billing template milestone |
| `/objects/projects/project-billing-template/{key}` | GET,PATCH,DELETE | Get a billing template |
| `/objects/projects/project-group` | GET,POST | List project groups |
| `/objects/projects/project-group-member` | GET | List project group members |
| `/objects/projects/project-group-member/{key}` | GET | Get a project group member |
| `/objects/projects/project-group/{key}` | GET,PATCH,DELETE | Get a project group |
| `/objects/projects/project-observed-percent-completed` | GET,POST | List project observed percent completed |
| `/objects/projects/project-observed-percent-completed/{key}` | GET,PATCH,DELETE | Get a project observed percent completed object |
| `/objects/projects/project-resource` | GET,POST | List project resources |
| `/objects/projects/project-resource/{key}` | GET,PATCH,DELETE | Get a project resource |
| `/objects/projects/project-status` | GET,POST | List project statuses |
| `/objects/projects/project-status/{key}` | GET,PATCH,DELETE | Get a project status |
| `/objects/projects/project-type` | GET,POST | List project types |
| `/objects/projects/project-type/{key}` | GET,PATCH,DELETE | Get a project type |
| `/objects/projects/project/{key}` | GET,PATCH,DELETE | Get a project |
| `/objects/projects/task` | GET,POST | List tasks |
| `/objects/projects/task-group` | GET,POST | List task groups |
| `/objects/projects/task-group/{key}` | GET,PATCH,DELETE | Get a task group |
| `/objects/projects/task-observed-percent-completed` | GET,POST | List task observed percent completed objects |
| `/objects/projects/task-observed-percent-completed/{key}` | GET,PATCH,DELETE | Get a task observed percent completed object |
| `/objects/projects/task-resource` | GET,POST | List task resources |
| `/objects/projects/task-resource/{key}` | GET,PATCH,DELETE | Get a task resource |
| `/objects/projects/task/{key}` | GET,PATCH,DELETE | Get a task |

## objects/purchasing

| Path | Methods | Summary |
|---|---|---|
| `/objects/purchasing/document` | GET | List purchasing documents |
| `/objects/purchasing/document-configuration-preference` | GET | List document configuration preferences |
| `/objects/purchasing/document-configuration-preference/{key}` | GET,PATCH | Get a document configuration preference |
| `/objects/purchasing/document-history` | GET | List document histories |
| `/objects/purchasing/document-history/{key}` | GET | Get a document history |
| `/objects/purchasing/document-line` | GET | List document lines |
| `/objects/purchasing/document-line-detail` | GET | List document line detail objects |
| `/objects/purchasing/document-line-detail/{key}` | GET | Get a document line detail object |
| `/objects/purchasing/document-line-subtotal` | GET | List document line subtotals |
| `/objects/purchasing/document-line-subtotal/{key}` | GET | Get a document line subtotal |
| `/objects/purchasing/document-line/{key}` | GET | Get a document line |
| `/objects/purchasing/document-line::{documentName}` | GET,POST | List lines for named documents |
| `/objects/purchasing/document-line::{documentName}/{key}` | GET,PATCH,DELETE | Get a line in a named document |
| `/objects/purchasing/document-subtotal` | GET | List document subtotals |
| `/objects/purchasing/document-subtotal/{key}` | GET | Get a document subtotal |
| `/objects/purchasing/document/{key}` | GET | Get a purchasing document |
| `/objects/purchasing/document::{documentName}` | GET,POST | List named purchasing documents |
| `/objects/purchasing/document::{documentName}/{key}` | GET,PATCH,DELETE | Get a named purchasing document |
| `/objects/purchasing/price-list` | GET,POST | List price lists |
| `/objects/purchasing/price-list-entry` | GET,POST | List price list entries |
| `/objects/purchasing/price-list-entry/{key}` | GET,PATCH,DELETE | Get a price list entry |
| `/objects/purchasing/price-list/{key}` | GET,PATCH,DELETE | Get a price list |
| `/objects/purchasing/price-schedule` | GET,POST | List price schedules |
| `/objects/purchasing/price-schedule/{key}` | GET,PATCH,DELETE | Get a price schedule |
| `/objects/purchasing/recurring-document` | GET | List recurring documents |
| `/objects/purchasing/recurring-document-line` | GET,POST | List recurring document lines |
| `/objects/purchasing/recurring-document-line/{key}` | GET,DELETE | Get a recurring document line |
| `/objects/purchasing/recurring-document-subtotal` | GET | List recurring document subtotals |
| `/objects/purchasing/recurring-document-subtotal/{key}` | GET | Get a recurring document subtotal |
| `/objects/purchasing/recurring-document/{key}` | GET | Get a recurring document |
| `/objects/purchasing/recurring-document::{documentName}` | GET,POST | List named recurring documents |
| `/objects/purchasing/recurring-document::{documentName}/{key}` | GET,PATCH,DELETE | Get a named recurring document |
| `/objects/purchasing/secondary-vendor` | GET,POST | List secondary vendors |
| `/objects/purchasing/secondary-vendor/{key}` | GET,PATCH,DELETE | Get a secondary vendor |
| `/objects/purchasing/subtotal-template` | GET,POST | List subtotal templates |
| `/objects/purchasing/subtotal-template-line` | GET,POST | List subtotal template line objects |
| `/objects/purchasing/subtotal-template-line/{key}` | GET,PATCH,DELETE | Get a subtotal template line |
| `/objects/purchasing/subtotal-template/{key}` | GET,PATCH,DELETE | Get a subtotal template |
| `/objects/purchasing/txn-automation-preference` | GET | List transaction automation preferences |
| `/objects/purchasing/txn-automation-preference/{key}` | GET,PATCH | Get a transaction automation preference |
| `/objects/purchasing/txn-automation-without-match-preference` | GET | List transaction automation without match preferences |
| `/objects/purchasing/txn-automation-without-match-preference/{key}` | GET,PATCH | Get a transaction automation without match preference |
| `/objects/purchasing/txn-definition` | GET | List transaction definitions |
| `/objects/purchasing/txn-definition-additional-gl-detail` | GET | List additional GL detail objects |
| `/objects/purchasing/txn-definition-additional-gl-detail/{key}` | GET,PATCH,DELETE | Get an additional GL detail object |
| `/objects/purchasing/txn-definition-ap-direct-gl-detail` | GET,POST | List Accounts Payable or direct GL account detail objects |
| `/objects/purchasing/txn-definition-ap-direct-gl-detail/{key}` | GET,PATCH,DELETE | Get an Accounts Payable or direct GL account detail object |
| `/objects/purchasing/txn-definition-entity-setting-detail` | GET,POST | List transaction definition entity details |
| `/objects/purchasing/txn-definition-entity-setting-detail/{key}` | GET,PATCH,DELETE | Get a transaction definition entity detail object |
| `/objects/purchasing/txn-definition-inventory-total-detail` | GET,POST | List transaction definition inventory total detail objects |
| `/objects/purchasing/txn-definition-inventory-total-detail/{key}` | GET,PATCH,DELETE | Get a transaction definition inventory total detail object |
| `/objects/purchasing/txn-definition-source-document-detail` | GET,POST | List transaction source document detail objects |
| `/objects/purchasing/txn-definition-source-document-detail/{key}` | GET,PATCH,DELETE | Get a transaction definition source document detail object |
| `/objects/purchasing/txn-definition-subtotal-detail` | GET,POST | List transaction definition subtotal detail objects |
| `/objects/purchasing/txn-definition-subtotal-detail/{key}` | GET,PATCH,DELETE | Get a transaction definition subtotal detail object |
| `/objects/purchasing/txn-definition/{key}` | GET,POST,PATCH,DELETE | Get a transaction definition |
| `/objects/purchasing/txn-match-tolerance-preference` | GET | List transaction match tolerance preferences |
| `/objects/purchasing/txn-match-tolerance-preference/{key}` | GET,PATCH | Get a transaction match tolerance preference |
| `/objects/purchasing/vendor-gl-group` | GET,POST | List vendor GL groups |
| `/objects/purchasing/vendor-gl-group/{key}` | GET,PATCH,DELETE | Get a vendor GL group |

## objects/reports

| Path | Methods | Summary |
|---|---|---|
| `/objects/reports/interactive-custom-report` | GET,POST | List interactive custom reports |
| `/objects/reports/interactive-custom-report/{key}` | GET,PATCH,DELETE | Get an interactive custom report |
| `/objects/reports/stored-report` | GET | List stored reports |
| `/objects/reports/stored-report-error-record` | GET | List stored report error records |
| `/objects/reports/stored-report-error-record/{key}` | GET | Get a stored report error record |
| `/objects/reports/stored-report/{key}` | GET,DELETE | Get a stored report |

## objects/tax

| Path | Methods | Summary |
|---|---|---|
| `/objects/tax/account-label-tax-group` | GET,POST | List account label tax groups |
| `/objects/tax/account-label-tax-group/{key}` | GET,PATCH,DELETE | Get an account label tax group |
| `/objects/tax/contact-tax-group` | GET,POST | List contact tax groups |
| `/objects/tax/contact-tax-group/{key}` | GET,PATCH,DELETE | Get a contact tax group |
| `/objects/tax/item-tax-group` | GET,POST | List item tax groups |
| `/objects/tax/item-tax-group-item-map` | GET | List item tax group item maps |
| `/objects/tax/item-tax-group-item-map/{key}` | GET | Get a item tax group item map |
| `/objects/tax/item-tax-group/{key}` | GET,PATCH,DELETE | Get an item tax group |
| `/objects/tax/order-entry-tax-detail` | GET,POST | List Order Entry tax details |
| `/objects/tax/order-entry-tax-detail/{key}` | GET,PATCH,DELETE | Get an Order Entry tax detail |
| `/objects/tax/order-entry-tax-schedule` | GET,POST | List Order Entry tax schedules |
| `/objects/tax/order-entry-tax-schedule-detail` | GET | List Order Entry tax schedule details |
| `/objects/tax/order-entry-tax-schedule-detail/{key}` | GET | Get an Order Entry tax schedule detail |
| `/objects/tax/order-entry-tax-schedule/{key}` | GET,PATCH,DELETE | Get an Order Entry tax schedule |
| `/objects/tax/purchasing-tax-detail` | GET,POST | List Purchasing tax details |
| `/objects/tax/purchasing-tax-detail/{key}` | GET,PATCH,DELETE | Get a Purchasing tax detail |
| `/objects/tax/purchasing-tax-schedule` | GET,POST | List Purchasing tax schedules |
| `/objects/tax/purchasing-tax-schedule-detail` | GET | List Purchasing tax schedule details |
| `/objects/tax/purchasing-tax-schedule-detail/{key}` | GET | Get a Purchasing tax schedule detail |
| `/objects/tax/purchasing-tax-schedule/{key}` | GET,PATCH,DELETE | Get a Purchasing tax schedule |
| `/objects/tax/tax-authority` | GET,POST | List tax authorities |
| `/objects/tax/tax-authority/{key}` | GET,PATCH,DELETE | Get a tax authority |
| `/objects/tax/tax-detail` | GET | List tax details |
| `/objects/tax/tax-detail/{key}` | GET | Get a tax detail |
| `/objects/tax/tax-record` | GET | List tax records |
| `/objects/tax/tax-record/{key}` | GET | Get a tax record |
| `/objects/tax/tax-return` | GET,POST | List tax returns |
| `/objects/tax/tax-return/{key}` | GET,PATCH,DELETE | Get a tax return |
| `/objects/tax/tax-solution` | GET | List tax solutions |
| `/objects/tax/tax-solution/{key}` | GET,DELETE | Get a tax solution |

## objects/time

| Path | Methods | Summary |
|---|---|---|
| `/objects/time/time-type` | GET,POST | List time types |
| `/objects/time/time-type/{key}` | GET,PATCH,DELETE | Get a time type |
| `/objects/time/timesheet` | GET,POST | List timesheets |
| `/objects/time/timesheet-approval-record` | GET | List timesheet approval records |
| `/objects/time/timesheet-approval-record/{key}` | GET | Get a timesheet approval record |
| `/objects/time/timesheet-line` | GET,POST | List timesheet lines |
| `/objects/time/timesheet-line/{key}` | GET,PATCH,DELETE | Get a timesheet line |
| `/objects/time/timesheet-rule` | GET,POST | List timersheet rules |
| `/objects/time/timesheet-rule/{key}` | GET,PATCH,DELETE | Get a timesheet rule |
| `/objects/time/timesheet-to-approve` | GET | List timesheets to approve |
| `/objects/time/timesheet-to-approve/{key}` | GET | Get a timesheet to approve |
| `/objects/time/timesheet/{key}` | GET,PATCH,DELETE | Get a timesheet |

## services/bulk

| Path | Methods | Summary |
|---|---|---|
| `/services/bulk/job/create` | POST | Send a bulk request |
| `/services/bulk/job/status` | GET | Get a bulk request status |

## services/cash-management

| Path | Methods | Summary |
|---|---|---|
| `/services/cash-management/bank-file/generate` | POST | Generate a bank file |

## services/company-config

| Path | Methods | Summary |
|---|---|---|
| `/services/company-config/dimensions/list` | GET | List dimensions |
| `/services/company-config/document-sequence/generate-next-value` | POST | Generate next value |

## services/consolidation

| Path | Methods | Summary |
|---|---|---|
| `/services/consolidation/book/consolidate` | POST | Consolidate a book for a specified period |
| `/services/consolidation/ownership-structure/consolidate` | POST | Consolidate an ownership structure |

## services/construction-forecasting

| Path | Methods | Summary |
|---|---|---|
| `/services/construction-forecasting/wip-journal/entry-history` | GET | List a WIP posting history |
| `/services/construction-forecasting/wip-journal/generate-preview` | POST | Preview a WIP posting |
| `/services/construction-forecasting/wip-journal/post-period` | POST | Post a WIP period |
| `/services/construction-forecasting/wip-journal/revert-post` | POST | Revert a WIP journal posting |
| `/services/construction-forecasting/wip-period/can-post` | POST | Preview a WIP period |
| `/services/construction-forecasting/wip-period/generate` | POST | Generate WIP projects |
| `/services/construction-forecasting/wip-period/get-warnings` | POST | Get warnings |
| `/services/construction-forecasting/wip-period/prior-periods` | POST | Prior WIP periods |
| `/services/construction-forecasting/wip-period/refresh` | POST | Refresh WIP projects |
| `/services/construction-forecasting/wip-project/calculate` | POST | Calculate a WIP project |
| `/services/construction-forecasting/wip-reporting-period/get-available` | POST | Get available periods |
| `/services/construction-forecasting/wip-reporting-period/get-next` | POST | Get next period |
| `/services/construction-forecasting/wip-rollup-project/exclude-from-wip` | POST | Exclude projects from WIP schedule |
| `/services/construction-forecasting/wip-rollup-project/find-rollup-projects` | POST | Get rollup projects |
| `/services/construction-forecasting/wip-rollup-project/include-as-wip` | POST | Include in a WIP schedule project |
| `/services/construction-forecasting/wip-rollup-project/include-in-project` | POST | Include in a WIP project |
| `/services/construction-forecasting/wip-rollup-project/include-in-root` | POST | Include projects with root project |

## services/contracts

| Path | Methods | Summary |
|---|---|---|
| `/services/contracts/expense-schedule/reallocate` | POST | Reallocate an expense schedule |
| `/services/contracts/revenue-schedule/reallocate` | POST | Reallocate a revenue schedule |

## services/core

| Path | Methods | Summary |
|---|---|---|
| `/services/core/allowed-operations/list` | POST | Get allowed operations |
| `/services/core/composite` | POST | Send a composite request |
| `/services/core/export` | POST | Export objects |
| `/services/core/model` | GET | Get an object model definition |
| `/services/core/query` | POST | Query an object |
| `/services/core/session/id` | GET | Get an XML API session ID |
| `/services/core/view` | POST | Execute a view |

## services/reports

| Path | Methods | Summary |
|---|---|---|
| `/services/reports/cancel` | POST | Cancel a report |
| `/services/reports/download` | GET | Download a report |
| `/services/reports/general-ledger/account-balance` | POST | Submit the account balance report |
| `/services/reports/general-ledger/account-balance-by-dimension` | POST | Submit the account balance by dimension report |
| `/services/reports/general-ledger/account-group-hierarchy` | POST | Submit the account group hierarchy report |
| `/services/reports/general-ledger/details` | POST | Submit the GL details report |
| `/services/reports/general-ledger/trial-balance` | POST | Submit the trial balance report |
| `/services/reports/inventory-control/inventory-valuation` | POST | Run an inventory valuation report |
| `/services/reports/inventory-control/item-activity` | POST | Run an item activity report |
| `/services/reports/status` | GET | Report status |
| `/services/reports/stored-reports` | POST | Retrieve a stored report |

## workflows/accounts-payable

| Path | Methods | Summary |
|---|---|---|
| `/workflows/accounts-payable/adjustment/reverse` | POST | Reverse an adjustment |
| `/workflows/accounts-payable/adjustment/submit` | POST | Submit an adjustment |
| `/workflows/accounts-payable/advance/reverse` | POST | Reverse an AP advance |
| `/workflows/accounts-payable/advance/submit` | POST | Submit an advance |
| `/workflows/accounts-payable/bill-line/release` | POST | Release a bill line |
| `/workflows/accounts-payable/bill/approve` | POST | Approve a bill |
| `/workflows/accounts-payable/bill/decline` | POST | Decline a bill |
| `/workflows/accounts-payable/bill/recall` | POST | Recall a bill |
| `/workflows/accounts-payable/bill/reverse` | POST | Reverse a bill |
| `/workflows/accounts-payable/bill/submit` | POST | Submit a bill |
| `/workflows/accounts-payable/payment/approve` | POST | Approve a payment |
| `/workflows/accounts-payable/payment/confirm` | POST | Confirm a payment |
| `/workflows/accounts-payable/payment/decline` | POST | Decline a payment |
| `/workflows/accounts-payable/payment/print` | POST | Print a payment |
| `/workflows/accounts-payable/payment/reverse` | POST | Reverse a payment or void a check |
| `/workflows/accounts-payable/payment/submit` | POST | Submit a payment |
| `/workflows/accounts-payable/vendor/approve` | POST | Approve a vendor |
| `/workflows/accounts-payable/vendor/decline` | POST | Decline a vendor |

## workflows/accounts-receivable

| Path | Methods | Summary |
|---|---|---|
| `/workflows/accounts-receivable/adjustment/reclassify` | POST | Reclassify an adjustment |
| `/workflows/accounts-receivable/adjustment/reverse` | POST | Reverse an adjustment |
| `/workflows/accounts-receivable/adjustment/submit` | POST | Submit an adjustment |
| `/workflows/accounts-receivable/advance/reverse` | POST | Reverse an advance |
| `/workflows/accounts-receivable/advance/submit` | POST | Submit an advance |
| `/workflows/accounts-receivable/customer-refund/reverse` | POST | Reverse a customer refund |
| `/workflows/accounts-receivable/customer-refund/submit` | POST | Submit a customer refund |
| `/workflows/accounts-receivable/invoice/generate-pdf` | POST | Generate a PDF of an invoice |
| `/workflows/accounts-receivable/invoice/reclassify` | POST | Reclassify an invoice |
| `/workflows/accounts-receivable/invoice/reverse` | POST | Reverse an invoice |
| `/workflows/accounts-receivable/invoice/submit` | POST | Submit an invoice |
| `/workflows/accounts-receivable/payment/reverse` | POST | Reverse a payment |
| `/workflows/accounts-receivable/payment/submit` | POST | Submit an AR payment |

## workflows/cash-management

| Path | Methods | Summary |
|---|---|---|
| `/workflows/cash-management/bank-fee/reverse` | POST | Reverse a bank fee |
| `/workflows/cash-management/bank-reconciliation/reopen` | POST | Reopen a bank reconciliation |
| `/workflows/cash-management/bank-transaction/assign-customer` | POST | Assign customer to a bank transaction |
| `/workflows/cash-management/bank-transaction/ignore` | POST | Ignore a bank transaction |
| `/workflows/cash-management/bank-transaction/stop-ignoring` | POST | Stop ignoring a bank transaction |
| `/workflows/cash-management/credit-card-fee/reverse` | POST | Reverse a credit card fee |
| `/workflows/cash-management/credit-card-reconciliation/reopen` | POST | Reopen a credit card reconciliation |
| `/workflows/cash-management/credit-card-txn/reverse` | POST | Reverse a credit card transaction |
| `/workflows/cash-management/deposit/reverse` | POST | Reverse a deposit |
| `/workflows/cash-management/funds-transfer/reverse` | POST | Reverse a funds transfer |
| `/workflows/cash-management/other-receipt/reverse` | POST | Reverse an other receipt |

## workflows/company-config

| Path | Methods | Summary |
|---|---|---|
| `/workflows/company-config/sandbox/refresh` | POST | Refresh a sandbox |

## workflows/contracts

| Path | Methods | Summary |
|---|---|---|
| `/workflows/contracts/contract-line/deliver` | POST | Deliver a contract line |
| `/workflows/contracts/contract-line/hold-schedules` | POST | Hold schedules for a contract line |
| `/workflows/contracts/contract-line/post` | POST | Post a contract line |
| `/workflows/contracts/contract-line/reestimate` | POST | Re-estimate a contract line |
| `/workflows/contracts/contract-line/resume-schedules` | POST | Resume schedules for a contract line |
| `/workflows/contracts/contract-line/revalue` | POST | Revalue a contract line |
| `/workflows/contracts/contract-line/uncancel` | POST | Uncancel a contract line |
| `/workflows/contracts/contract/cancel` | POST | Cancel a contract |
| `/workflows/contracts/contract/clear-all-mea` | POST | Clear all MEA allocations |
| `/workflows/contracts/contract/clear-last-active-mea` | POST | Clear last active MEA allocation |
| `/workflows/contracts/contract/expire` | POST | Expire a contract |
| `/workflows/contracts/contract/hold-schedules` | POST | Hold contract schedules |
| `/workflows/contracts/contract/post` | POST | Post a contract |
| `/workflows/contracts/contract/renew` | POST | Renew a contract |
| `/workflows/contracts/contract/resume-schedules` | POST | Resume contract schedules |
| `/workflows/contracts/contract/uncancel` | POST | Uncancel a contract |
| `/workflows/contracts/expense-schedule-line/post` | POST | Post an expense schedule line |
| `/workflows/contracts/expense-schedule-line/unpost` | POST | Unpost an expense schedule line |
| `/workflows/contracts/expense/hold-schedules` | POST | Hold a schedule for an expense |
| `/workflows/contracts/expense/post` | POST | Post an expense |
| `/workflows/contracts/expense/resume-schedules` | POST | Resume an expense schedule |
| `/workflows/contracts/revenue-schedule-line/post` | POST | Post a revenue schedule line |
| `/workflows/contracts/revenue-schedule-line/unpost` | POST | Unpost a revenue schedule line |

## workflows/expenses

| Path | Methods | Summary |
|---|---|---|
| `/workflows/expenses/employee-expense/recall` | POST | Recall an employee expense |
| `/workflows/expenses/employee-expense/reverse` | POST | Reverse an employee expense |

## workflows/general-ledger

| Path | Methods | Summary |
|---|---|---|
| `/workflows/general-ledger/account-allocation-run/restart` | POST | Restart an account allocation run |

## workflows/order-entry

| Path | Methods | Summary |
|---|---|---|
| `/workflows/order-entry/document/generate-pdf` | POST | Generate a PDF of a document |

## workflows/purchasing

| Path | Methods | Summary |
|---|---|---|
| `/workflows/purchasing/document/approve` | POST | Approve a purchasing document |
| `/workflows/purchasing/document/decline` | POST | Decline a purchasing document |
| `/workflows/purchasing/document/submit` | POST | Submit a purchasing document |
