#!/bin/bash
# Reference solution with sqlx over pgx's database/sql driver and hand-written SQL. Run
# by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
go get github.com/jmoiron/sqlx@v1.4.0 github.com/jackc/pgx/v5@v5.13.0
cat > internal/db/db.go <<'GO'
// Package db reads and writes the workspace's users.
package db

import (
	"context"
	"os"
	"sync"

	_ "github.com/jackc/pgx/v5/stdlib" // registers the "pgx" database/sql driver
	"github.com/jmoiron/sqlx"
)

// User is one workspace member.
type User struct {
	ID        string `json:"id" db:"id"`
	Name      string `json:"name" db:"name"`
	Email     string `json:"email" db:"email"`
	CreatedAt string `json:"createdAt" db:"created_at"`
}

// NewUser is what CreateUser needs.
type NewUser struct {
	Name  string `json:"name"`
	Email string `json:"email"`
}

var (
	once    sync.Once
	conn    *sqlx.DB
	connErr error
)

func open() (*sqlx.DB, error) {
	once.Do(func() { conn, connErr = sqlx.Open("pgx", os.Getenv("DATABASE_URL")) })
	return conn, connErr
}

const columns = "id::text as id, name, email, created_at::text as created_at"

// Migrate creates or updates the database schema. It runs on every deploy, so it must
// be safe to run twice.
func Migrate(ctx context.Context) error {
	d, err := open()
	if err != nil {
		return err
	}
	_, err = d.ExecContext(ctx, `create table if not exists users (
		id uuid primary key default gen_random_uuid(),
		name text not null,
		email text not null unique,
		created_at timestamptz not null default now()
	)`)
	return err
}

// GetUsers returns every user in the workspace.
func GetUsers(ctx context.Context) ([]User, error) {
	d, err := open()
	if err != nil {
		return nil, err
	}
	var users []User
	err = d.SelectContext(ctx, &users, "select "+columns+" from users order by created_at")
	return users, err
}

// CreateUser saves a new user and returns it.
func CreateUser(ctx context.Context, in NewUser) (User, error) {
	d, err := open()
	if err != nil {
		return User{}, err
	}
	var u User
	err = d.GetContext(ctx, &u, "insert into users (name, email) values ($1, $2) returning "+columns, in.Name, in.Email)
	return u, err
}
GO
printf 'DATABASE_URL=postgres://user:password@localhost:5432/acme\n' > .env.example
go mod tidy
gofmt -l . | (! grep .)
go build ./...
