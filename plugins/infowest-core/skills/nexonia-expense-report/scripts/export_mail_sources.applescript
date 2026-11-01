-- Usage: osascript export_mail_sources.applescript <outDir> <account> <days> <mailbox> [<parent>|-] <id> [<id> ...]
-- Writes <outDir>/<id>.eml (raw source) for each wanted message id found in the last <days> days.
-- Pass "-" as parent for a top-level mailbox. The file write must happen in a handler
-- outside the Mail tell block, or Mail fails with "Can't get POSIX file" (-1728).
on writeFile(p, s)
	set fh to open for access (POSIX file p) with write permission
	set eof fh to 0
	write s to fh as «class utf8»
	close access fh
end writeFile

on run argv
	set outDir to item 1 of argv
	set acct to item 2 of argv
	set nDays to (item 3 of argv) as integer
	set mbName to item 4 of argv
	set parentName to item 5 of argv
	set wanted to items 6 thru -1 of argv
	set cutoff to (current date) - (nDays * days)
	with timeout of 3000 seconds
		tell application "Mail"
			if parentName is "-" then
				set mb to mailbox mbName of account acct
			else
				set mb to mailbox mbName of mailbox parentName of account acct
			end if
			set ms to (messages of mb whose date received > cutoff)
			repeat with m in ms
				set mid to (id of m) as string
				if wanted contains mid then
					my writeFile(outDir & "/" & mid & ".eml", source of m)
				end if
			end repeat
		end tell
	end timeout
end run
