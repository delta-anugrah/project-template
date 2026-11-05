"use client";

import { useTranslations } from "next-intl";
import type { ChangeEvent, ComponentProps } from "react";

/** Matches minPasswordLength in apps/api/src/auth/better-auth.ts. */
const MIN_PASSWORD_LENGTH = 12;

export type FieldProps = Omit<ComponentProps<"input">, "onChange" | "value"> & {
  label: string;
  value: string;
  hint?: string;
  onValue: (value: string) => void;
};

/** A labelled text input; the hint is tied to it for screen readers. */
export function Field({ label, hint, value, onValue, id, ...input }: FieldProps) {
  const hintId = `${id}-hint`;
  return (
    <div className="flex flex-col gap-1">
      <label htmlFor={id} className="text-sm font-medium">
        {label}
      </label>
      <input
        id={id}
        value={value}
        aria-describedby={hint === undefined ? undefined : hintId}
        onChange={(event: ChangeEvent<HTMLInputElement>) => onValue(event.target.value)}
        className="h-9 rounded-md border border-border bg-background px-3 text-sm outline-none focus-visible:ring-2 focus-visible:ring-ring"
        {...input}
      />
      {hint === undefined ? null : (
        <p id={hintId} className="text-sm text-muted-foreground">
          {hint}
        </p>
      )}
    </div>
  );
}

type ValueProps = Pick<FieldProps, "value" | "onValue">;

export function EmailField(props: ValueProps) {
  const t = useTranslations("auth");
  return (
    <Field id="email" label={t("email")} type="email" autoComplete="email" required {...props} />
  );
}

/** A new password gets the length hint and the browser's password-manager hint; the current one does not. */
export function PasswordField({
  isNew = false,
  label,
  ...props
}: ValueProps & { isNew?: boolean; label?: string }) {
  const t = useTranslations("auth");
  return (
    <Field
      id="password"
      label={label ?? t("password")}
      type="password"
      autoComplete={isNew ? "new-password" : "current-password"}
      required
      minLength={isNew ? MIN_PASSWORD_LENGTH : undefined}
      hint={isNew ? t("signUp.passwordHint") : undefined}
      {...props}
    />
  );
}
