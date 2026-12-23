import express from "express";
import { getUsers } from "./db.ts";
import { fetchPrice } from "./pricing.ts";

/** Builds the Express app. server.ts listens; tests call createApp() directly. */
export function createApp(): express.Express {
  const app = express();
  app.use(express.json());

  app.get("/health", (_req, res) => {
    res.json({ status: "ok" });
  });

  app.get("/users", async (_req, res) => {
    const users = await getUsers();
    res.json(users.map(({ id, name, email }) => ({ id, name, email })));
  });

  app.get("/prices/:sku", async (req, res) => {
    const price = await fetchPrice(req.params.sku);
    if (!price) {
      res.status(404).json({ error: "unknown sku" });
      return;
    }
    res.json(price);
  });

  return app;
}
