---
name: iw-google-users
description: >-
  Build Google Workspace bulk-user CSVs for InfoWest's infowest.team tenant: add new staff,
  bulk-update existing users' title, department, manager, employee ID and work phone from
  BambooHR, and list employees missing a Google account (who also need an Authentik SSO
  identity). Use whenever the user mentions infowest.team, the Google Admin console's bulk
  upload or "Bulk update users" CSV, onboarding staff into Google, an upload error like "Empty
  Password [Required]", or syncing BambooHR to Google, even without saying "Workspace". Pairs
  with bamboohr-api for the data; NOT for Gmail, Drive or Calendar content.
---

# InfoWest Google Workspace users

InfoWest staff have Google Workspace accounts on `infowest.team`, signed in through Authentik
SSO. Accounts are managed with the Admin console's CSV uploads; this skill builds those CSVs
from BambooHR and catches the mistakes that make an upload fail or quietly break sign-in.
Nothing here calls Google: the operator uploads the files, and every upload changes live
accounts, so say what a file will change before handing it over.

## The SSO naming rule

Authentik authenticates staff as `user@infowest.com` and the login is rewritten to
`user@infowest.team`. **The `.team` local part must equal the person's `infowest.com` local
part**, or SSO lands on an account that doesn't exist. Derive every `.team` address from the
BambooHR work email, never from the person's name (`jdoe@infowest.com` gets `jdoe@`, not
`john.doe@`). A legacy account that breaks the rule gets renamed in the Admin console (Google
keeps the old address as an alias); pass `--rename OLD=NEW` so the CSVs use the new address.

## Workflow

1. **Export current users** (Admin console > Directory > Users > Download users, all columns)
   and ask the operator for any pending import lists. These are the account universe that
   manager emails resolve against.
2. **Pull BambooHR** with the bamboohr-api skill's CLI, using the dataset (the directory has no
   manager email and the roster drops department and manager); the exact command is in the
   docstring of `scripts/gws_users.py` (`python3 scripts/gws_users.py -h`).
3. **Build the files** with `scripts/gws_users.py` (stdlib only; run it by its full path under
   this skill's base directory):

   ```bash
   gws_users.py missing --bamboo bamboo.json --accounts users.csv [new.csv ...] > missing.csv
   gws_users.py new-rows new.csv jdoe@infowest.com --bamboo bamboo.json
   gws_users.py enrich new.csv new-enriched.csv --bamboo bamboo.json --accounts users.csv
   gws_users.py enrich users.csv users-update.csv --update --bamboo bamboo.json --accounts new.csv
   ```

   `missing` lists people with no Google account, who also need an Authentik identity (its
   `Email (SSO)` column is the identity to create there); it can't see someone who has a Google
   account but no Authentik identity. `--exclude-type Contractor` drops contractors when the
   operator wants that; ask, since some contractor roles do get accounts.
4. **Read the warnings** on stderr and resolve each one with the operator before upload.
   `new-rows` skips an address already in the file, so re-running it is safe.
5. **Check every Work Phone `enrich` filled** against the DID and extension lists (see Phone
   numbers): it takes BambooHR's `workPhoneExt` as given, and a wrong number can't be undone by
   a later CSV, since a blank cell never clears a field.
6. **Upload order:** renames first, since `--rename` writes the new address into the files;
   then **Add new users** and **Bulk update users**. A manager email may name an account
   created later in the same file: Google accepted that on a 2026-10-20 import.

`enrich` only fills empty fields: values already in Google win over BambooHR. The one exception
is a work phone that is just the office main line, a placeholder, which BambooHR's number with
an extension replaces.

## Phone numbers

Work Phone is the person's InfoWest DID when they have one, otherwise the main line with their
extension, written `435-674-0165 x2500`; field staff with neither get no work number. Personal
cells belong in Mobile Phone, filled only where it's empty. The sources, in order of trust:

- **DIDs**: the IW-CallData connector's `DID_Reference` tool (`category` `direct_line` and
  `sales`, `mode` `list`). A number that isn't there is not an InfoWest line, even when it
  equals the person's recovery phone; some staff use their DID as the recovery phone.
- **Extensions**: the phone system's user list (ask the operator to paste it). It beats
  BambooHR's `workPhoneExt`, which has been seen carrying someone else's extension. Skip
  shared lines (NOC, desks, guest, fax, product-usage) and entries on non-infowest.com emails.
- **Cells**: an existing Work Phone that is neither a DID nor the main line is almost always a
  cell; so is a Slack profile phone. Slack's user search returns nothing for an email and no
  phone in results, so search by last name, confirm the email, then read the profile; some
  profiles hold only an extension.

Moving a cell out of Work Phone needs a real value written over it (DID or extension), or a
manual clear: see the blank-cell gotcha below.

## Upload gotchas

- **Bulk update keeps passwords via the export's `****` mask.** A blank `Password [Required]`
  fails every row ("Empty Password [Required] in rows 2, 3, ..."); `--update` keeps or restores
  the mask. If the dialog reports errors on every row, Cancel rather than Continue.
- **A blank cell never clears a field** on Bulk update users; it means "no change". Moving a
  number from Work Phone to Mobile Phone by CSV leaves it in both. Clearing takes the Admin
  console, GAM, or a Directory API `users.patch` (which replaces the whole `phones` list).
- **`Org Unit Path` is required and moves the user** to that OU. Keep the exported value on
  updates; on creates, ask which OU unless everyone sits at `/`.
- **`Change Password at Next Sign-In`** is applied on update too: keep the exported value, or a
  re-upload forces resets on everyone it says `True` for.
- **There is no alias column.** Aliases go through the Admin console (user > Alternate email
  addresses), GAM (`gam create alias <alias> user <user>`), or the Directory API
  (`users.aliases.insert`), and only on domains verified in the tenant. "Secondary Email"
  columns are contact info, not aliases.
- Unmatched rows on an update (deactivated accounts, people no longer in BambooHR) are dropped
  with a warning rather than uploaded unchanged; mention them to the operator.

## Privacy

The new-user CSVs carry initial passwords and every file carries staff contact details. Write
them in the operator's working folder, keep BambooHR exports in scratch space, and remind the
operator to delete the files once the uploads are done.

Directory sharing was off for the infowest.team tenant as of 2026-10-20 (a user's page reads
"Directory sharing is disabled for your organization"), so contact fields are admin-only;
that is what makes storing personal cells acceptable. Check it again before adding cells, since
turning sharing on would publish them to every user.
