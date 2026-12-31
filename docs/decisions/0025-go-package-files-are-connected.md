# 0025: Files of one Go package count as connected

Date: 2026-12-31. Status: accepted. Grader version 4.

**Problem.** A candidate pick only "works" if the picked library is connected to the code the
hidden tests call (`used_by_check`). We follow import lines in both directions. Go files in the
same folder form one package and use each other without an import, so a scheduler in
`internal/jobs/scheduler.go` looked unconnected to `internal/jobs/weekly_digest.go`. Both
library reference solutions for `background-jobs/go-chi` passed the hidden tests but were
recorded as not used. Correct agent code laid out the same way would have counted as failing.

**Decision.** In Go, all files of one folder are connected, except `_test.go` files, which are
not part of the built program.

**Effect on published results: none.** The 23 passing candidate picks on Go in study 001 whose
workspaces are saved were checked again and all keep their value. The recorded M1 run changes
only in `grader_version`.
