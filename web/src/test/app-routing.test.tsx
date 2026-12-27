import { rootRouteId } from "@tanstack/react-router";
import { describe, expect, it } from "vitest";

import { getRouter } from "@/router";

// Match routes without running loaders or rendering: loaders may need a server or
// network the test run lacks, and jsdom never loads the stylesheets React waits on.
describe("App routing", () => {
  it("matches a page for / instead of falling back to not found", () => {
    const matches = getRouter().matchRoutes("/");

    expect(matches.at(-1)?.routeId).toBe("/");
    expect(matches.at(-1)?.routeId).not.toBe(rootRouteId);
  });

  it("serves the app under the /dashboard base path", () => {
    expect(getRouter().options.basepath).toBe("/dashboard");
  });

  it("has '/' as its only route, with no server or AI routes", () => {
    expect(Object.keys(getRouter().routesByPath)).toEqual(["/"]);
  });
});
