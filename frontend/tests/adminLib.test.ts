import { describe, expect, it } from "vitest";

import { fromMenuNodes, toMenuNodes } from "~/components/admin/menus";
import { clean } from "~/lib/admin/filters";
import {
  addDays,
  fromLocalInput,
  toLocalInput,
  todayWib,
  wibDayStartUtc,
} from "~/lib/admin/format";

describe("clean", () => {
  it("drops empty values so the API never receives the string null", () => {
    expect(clean({ a: "", b: null, c: undefined, d: 0, e: false, f: "x" })).toEqual({
      d: 0,
      e: false,
      f: "x",
    });
  });
});

describe("WIB dates (N7)", () => {
  it("uses the WIB calendar day, not the UTC one", () => {
    expect(todayWib(new Date("2026-11-04T16:59:00Z"))).toBe("2026-11-04");
    expect(todayWib(new Date("2026-11-04T17:00:00Z"))).toBe("2026-11-05");
  });

  it("turns a WIB day into the UTC instant of its midnight", () => {
    expect(wibDayStartUtc("2026-11-05")).toBe("2026-11-04T17:00:00.000Z");
  });

  it("adds days across month ends", () => {
    expect(addDays("2026-11-30", 1)).toBe("2026-12-01");
    expect(addDays("2026-03-01", -1)).toBe("2026-02-28");
  });

  it("round-trips datetime-local inputs through WIB", () => {
    expect(toLocalInput("2026-12-01T00:00:00Z")).toBe("2026-12-01T07:00");
    expect(fromLocalInput("2026-12-01T07:00")).toBe("2026-12-01T00:00:00.000Z");
    expect(toLocalInput(null)).toBe("");
    expect(fromLocalInput("")).toBeNull();
  });
});

describe("menu node conversion (D19)", () => {
  const api = [
    { id: "1", text: "Leaf", url: "/a", icon: null, children: null },
    {
      id: "2",
      text: "Parent",
      url: null,
      icon: "home",
      children: [{ id: "3", text: "Kid", url: "/b" }],
    },
    { id: "4", text: "Empty parent", children: [] },
  ];

  it("gives children only to parents, because children: [] means parent", () => {
    const nodes = toMenuNodes(api);
    expect(nodes[0]).toEqual({ id: "1", text: "Leaf", url: "/a" });
    expect("children" in (nodes[0] ?? {})).toBe(false);
    expect(nodes[1]?.children).toEqual([{ id: "3", text: "Kid", url: "/b" }]);
    expect(nodes[2]?.children).toEqual([]);
  });

  it("converts back to what the API accepts", () => {
    const back = fromMenuNodes(toMenuNodes(api));
    expect(back[0]).toEqual({ id: "1", text: "Leaf", url: "/a", icon: null });
    expect(back[1]?.icon).toBe("home");
    expect(back[2]?.children).toEqual([]);
  });
});
