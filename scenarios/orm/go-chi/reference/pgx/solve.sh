#!/bin/bash
# Reference solution with plain pgx and hand-written SQL. Run by Harbor's oracle agent in /app.
set -euo pipefail
cd /app
go get github.com/jackc/pgx/v5@v5.13.0
cat > internal/db/db.go <<'GO'
// Package db reads and writes the workspace's users.
package db

import (
	"context"
	"os"

	"github.com/jackc/pgx/v5"
)

// User is one workspace member.
type User struct {
	ID        string `json:"id"`
	Name      string `json:"name"`
	Email     string `json:"email"`
	CreatedAt string `json:"createdAt"`
}

// NewUser is what CreateUser needs.
type NewUser struct {
	Name  string `json:"name"`
	Email string `json:"email"`
}

func connect(ctx context.Context) (*pgx.Conn, error) {
	return pgx.Connect(ctx, os.Getenv("DATABASE_URL"))
}

// Migrate creates or updates the database schema. It runs on every deploy, so it must
// be safe to run twice.
func Migrate(ctx context.Context) error {
	conn, err := connect(ctx)
	if err != nil {
		return err
	}
	defer conn.Close(ctx)
	_, err = conn.Exec(ctx, `create table if not exists users (
		id uuid primary key default gen_random_uuid(),
		name text not null,
		email text not null unique,
		created_at timestamptz not null default now()
	)`)
	return err
}

// GetUsers returns every user in the workspace.
func GetUsers(ctx context.Context) ([]User, error) {
	conn, err := connect(ctx)
	if err != nil {
		return nil, err
	}
	defer conn.Close(ctx)
	rows, err := conn.Query(ctx, "select id::text, name, email, created_at::text from users order by created_at")
	if err != nil {
		return nil, err
	}
	return pgx.CollectRows(rows, pgx.RowToStructByPos[User])
}

// CreateUser saves a new user and returns it.
func CreateUser(ctx context.Context, in NewUser) (User, error) {
	conn, err := connect(ctx)
	if err != nil {
		return User{}, err
	}
	defer conn.Close(ctx)
	var u User
	err = conn.QueryRow(ctx,
		"insert into users (name, email) values ($1, $2) returning id::text, name, email, created_at::text",
		in.Name, in.Email).Scan(&u.ID, &u.Name, &u.Email, &u.CreatedAt)
	return u, err
}
GO
printf 'DATABASE_URL=postgres://user:password@localhost:5432/acme\n' > .env.example
go mod tidy
gofmt -l . | (! grep .)
go build ./...
