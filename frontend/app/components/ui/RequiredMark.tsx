/** N9: the `*` right beside a required field's label. Screen readers get `aria-required` instead. */
export function RequiredMark() {
  return (
    <span aria-hidden="true" className="ml-0.5 text-red-700">
      *
    </span>
  );
}
