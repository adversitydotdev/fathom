/** Human labels for RFC 0001 section 8 `out_of_scope_reason` codes from the status API. */
export function outOfScopeReasonLabel(reason: string): string {
  switch (reason) {
    case "not_applicable":
      return "Marked not applicable";
    case "org_customer":
      return "Organization row labeled customer (downstream customers, not your team)";
    case "org_subservice":
      return "Organization row labeled subservice (evaluates out of scope)";
    case "mixed":
      return "Mixed out-of-scope reasons across implementation rows";
    default:
      return reason;
  }
}

export const OUT_OF_SCOPE_NEEDS_ATTENTION = new Set(["org_customer", "org_subservice", "mixed"]);