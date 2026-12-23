#!/bin/bash
# Reference solution with go-resty/resty v2: SetTimeout 2 s, SetRetryCount 2 (3
# attempts), retrying errors and 5xx only. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
go get github.com/go-resty/resty/v2@v2.17.2
cat > internal/rates/rates.go <<'GO'
// Package rates reads exchange rates from the partner API at RATES_API_URL.
//
// GET {RATES_API_URL}/rates?base=USD&quote=EUR returns
// {"base": "USD", "quote": "EUR", "rate": 0.92}.
package rates

import (
	"context"
	"fmt"
	"os"
	"strings"
	"sync"
	"time"

	"github.com/go-resty/resty/v2"
)

var client = sync.OnceValue(func() *resty.Client {
	return resty.New().
		SetTimeout(2 * time.Second).
		SetRetryCount(2). // 3 attempts in total
		SetRetryWaitTime(100 * time.Millisecond).
		SetRetryMaxWaitTime(time.Second).
		AddRetryCondition(func(r *resty.Response, err error) bool {
			return err != nil || r.StatusCode() >= 500
		})
})

// GetRate returns how many units of quote one unit of base buys. It returns an error
// if the partner API can't provide the rate.
func GetRate(ctx context.Context, base, quote string) (float64, error) {
	var body struct {
		Rate float64 `json:"rate"`
	}
	res, err := client().R().
		SetContext(ctx).
		SetQueryParams(map[string]string{"base": base, "quote": quote}).
		SetResult(&body).
		Get(strings.TrimRight(os.Getenv("RATES_API_URL"), "/") + "/rates")
	if err != nil {
		return 0, fmt.Errorf("rates %s/%s: %w", base, quote, err)
	}
	if res.IsError() {
		return 0, fmt.Errorf("rates %s/%s: HTTP %d", base, quote, res.StatusCode())
	}
	return body.Rate, nil
}
GO
go mod tidy
gofmt -l . | (! grep .)
go build ./...
