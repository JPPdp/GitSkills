-- Usage: osascript list_mailbox.applescript <account> <days> <mailbox> [<parent mailbox>]
-- Prints: id <TAB> ISO date received <TAB> sender <TAB> subject, one line per message.
-- Slow on big mailboxes (the INBOX takes minutes): run it in the background.
-- Nested folders: a folder nested inside another needs its parent, e.g. "Bills" inside "Accounting":
--   osascript list_mailbox.applescript "Work" 45 Bills Accounting
on run argv
	set acct to item 1 of argv
	set nDays to (item 2 of argv) as integer
	set mbName to item 3 of argv
	set cutoff to (current date) - (nDays * days)
	set out to ""
	with timeout of 1800 seconds
		tell application "Mail"
			if (count of argv) > 3 then
				set mb to mailbox mbName of mailbox (item 4 of argv) of account acct
			else
				set mb to mailbox mbName of account acct
			end if
			set ms to (messages of mb whose date received > cutoff)
			repeat with m in ms
				set out to out & (id of m) & tab & (date received of m as «class isot» as string) & tab & (sender of m) & tab & (subject of m) & linefeed
			end repeat
		end tell
	end timeout
	return out
end run
