import { z } from "zod";
import { today, cats, period } from "./finance.js";
const name = z.string().trim().min(1).max(64),
  id = z.string().regex(/^[\w-]{1,50}$/);
const date = z
  .string()
  .date()
  .min(10)
  .refine((d) => d >= "2000-01-01" && d <= today());
const money = z.number().int().min(0).max(99999999999),
  positive = money.min(1);
const list = (item, n) =>
  z
    .array(item)
    .max(n)
    .refine((xs) => new Set(xs.map((x) => x.id)).size === xs.length);
export const schema = z.object({
  name,
  opening: money,
  tx: list(
    z
      .object({
        id,
        name,
        date,
        amount: positive,
        type: z.enum(["Expense", "Income", "Investment"]),
        category: name,
      })
      .refine((t) => cats[t.type].includes(t.category)),
    3000,
  ),
  assets: list(
    z.object({
      id,
      name,
      date,
      amount: money,
      type: z.enum(["Asset", "Debt"]),
    }),
    500,
  ).refine(
    (xs) =>
      new Set(xs.map((x) => x.date + x.type + x.name.toLowerCase())).size ===
      xs.length,
  ),
  goals: list(
    z.object({
      id,
      name,
      target: positive,
      saved: money,
      due: z.string().date(),
    }),
    100,
  ),
  habits: list(
    z
      .object({
        id,
        name,
        start: date,
        freq: z.enum(["Daily", "Weekly", "Monthly"]),
        log: z.array(date).max(4000),
        remind: z.boolean(),
      })
      .refine(
        (h) =>
          h.log.every((x) => x >= h.start) &&
          new Set(h.log.map((x) => period(x, h.freq))).size === h.log.length,
      ),
    40,
  ),
});
