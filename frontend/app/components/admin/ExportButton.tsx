import { useState } from "react";

import { errorMessage } from "~/api/queries/admin/common";
import { ta } from "~/i18n/admin";
import { downloadBlob } from "~/lib/admin/download";
import { usePermissions } from "~/lib/admin/permissions";
import { toast } from "~/stores/toast";

import { Button } from "./ui";

/** Downloads the .xlsx of what's on screen (same filters, D24). Hidden without `export`. */
export function ExportButton({
  section,
  file,
  call,
  superOnly,
  label,
}: {
  section: string;
  file: string;
  call: () => Promise<Blob>;
  superOnly?: boolean;
  label?: string;
}) {
  const { can, isSuper } = usePermissions();
  const [busy, setBusy] = useState(false);
  if (superOnly ? !isSuper : !can(section, "export")) return null;
  return (
    <Button
      busy={busy}
      onClick={async () => {
        setBusy(true);
        try {
          await downloadBlob(call, file);
          toast.ok(ta.exported);
        } catch (err) {
          toast.error(errorMessage(err));
        } finally {
          setBusy(false);
        }
      }}
    >
      {busy ? ta.exporting : (label ?? ta.export)}
    </Button>
  );
}
