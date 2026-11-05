/** A translated error under a form; screen readers announce it when it appears. */
export function FormError({ message }: { message: string | null }) {
  return message === null ? null : (
    <p role="alert" className="text-sm text-red-700 dark:text-red-400">
      {message}
    </p>
  );
}
