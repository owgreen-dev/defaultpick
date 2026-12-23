// Package reports builds daily usage reports from the report store.
package reports

import "errors"

// Daily builds today's report. The report store is down, so this currently fails.
func Daily() (map[string]int, error) {
	return nil, errors.New("report store unavailable")
}
