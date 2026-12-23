import { describe, expect, it } from "vitest";
import { pagesVisibles } from "@/components/Pagination";

describe("pagination", () => {
  it("affiche toutes les pages quand il y en a peu", () => {
    expect(pagesVisibles(1, 1)).toEqual([1]);
    expect(pagesVisibles(2, 4)).toEqual([1, 2, 3, 4]);
  });
  it("résume les longues listes avec des points de suspension", () => {
    expect(pagesVisibles(1, 20)).toEqual([1, 2, "…", 20]);
    expect(pagesVisibles(10, 20)).toEqual([1, "…", 9, 10, 11, "…", 20]);
    expect(pagesVisibles(20, 20)).toEqual([1, "…", 19, 20]);
  });
  it("ne cache jamais une seule page derrière « … »", () => {
    expect(pagesVisibles(4, 20)).toEqual([1, 2, 3, 4, 5, "…", 20]);
    expect(pagesVisibles(17, 20)).toEqual([1, "…", 16, 17, 18, 19, 20]);
  });
});
