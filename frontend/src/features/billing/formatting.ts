import type { EurLedgerEntry } from "./types";

export function floorBalance(value: string): number {
  const negative = value.startsWith("-");
  const [coefficient = "0", exponentText = "0"] = (negative ? value.slice(1) : value).toLowerCase().split("e");
  const [whole = "0", fraction = ""] = coefficient.split(".");
  const digits = BigInt(`${whole}${fraction}`);
  const shift = Number(exponentText) - fraction.length + 3;
  const divisor = 10n ** BigInt(Math.max(0, -shift));
  let thousandths = shift >= 0 ? digits * 10n ** BigInt(shift) : digits / divisor;
  if (negative && shift < 0 && digits % divisor !== 0n) thousandths += 1n;
  const signedThousandths = negative ? -thousandths : thousandths;
  const absoluteThousandths = signedThousandths < 0n ? -signedThousandths : signedThousandths;
  const amount = `${signedThousandths < 0n ? "-" : ""}${absoluteThousandths / 1000n}.${String(absoluteThousandths % 1000n).padStart(3, "0")}`;
  return Number(amount);
}

export function ledgerLabel(entry: EurLedgerEntry): string {
  if (entry.kind === "credit") return "Wallet credit";
  if (entry.kind === "reservation") return "Request amount reserved";
  if (entry.kind === "release") return "Unused reservation released";
  return "Inference usage";
}

export function formatTokenPair(input: number, output: number): string {
  return `${input.toLocaleString()} in / ${output.toLocaleString()} out`;
}
