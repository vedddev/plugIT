import { Copy } from "lucide-react";
import { useToast } from "../services/toast";
import { Button } from "./Button";

/** A value that is shown only once, with a copy button. */
export function SecretDisplay({ label, secret, warning }: { label: string; secret: string; warning: string }) {
  const toast = useToast();
  return (
    <div>
      <div className="alert alert--warning">{warning}</div>
      <div className="form-field">
        <span className="form-field__label">{label}</span>
        <div className="secret-display">
          <code className="mono secret-display__value">{secret}</code>
          <Button
            variant="secondary"
            size="sm"
            onClick={() => {
              if (navigator.clipboard?.writeText) {
                navigator.clipboard
                  .writeText(secret)
                  .then(() => toast.show("success", "Copied", "Copied to the clipboard."))
                  .catch(() => toast.show("error", "Copy failed", "Copy it manually from the field above."));
              } else {
                toast.show("error", "Copy unsupported", "Copy it manually from the field above.");
              }
            }}
          >
            <Copy size={14} />
            Copy
          </Button>
        </div>
      </div>
    </div>
  );
}
