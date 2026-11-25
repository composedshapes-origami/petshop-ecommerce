import type { MediaRead } from "~/api/generated/api";
import { t } from "~/i18n/id";

import { SingleImageField } from "./SingleImageField";

const s = t.admin.branding;
const LABELS = {
  empty: s.logoEmpty,
  upload: s.logoUpload,
  replace: s.logoReplace,
  remove: s.logoRemove,
  uploading: s.logoUploading,
};

/**
 * Upload, replace or remove one brand logo (A17). The upload only creates the
 * image: it reaches the shop once the draft holding its ID is published (D31).
 */
export function BrandLogoField(props: {
  id: string;
  label: string;
  hint: string;
  /** The colour this logo sits on in the shop, so staff can judge it. */
  background: string;
  image: MediaRead | null;
  onChange: (image: MediaRead | null) => void;
  disabled?: boolean;
}) {
  return <SingleImageField {...props} purpose="brand" labels={LABELS} />;
}
