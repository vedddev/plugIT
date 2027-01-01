import { useState, type FormEvent } from "react";
import { Plus, ShieldOff } from "lucide-react";
import { TopBar } from "../layouts/TopBar";
import { Button } from "../components/Button";
import { DataTable, type Column } from "../components/DataTable";
import { EmptyState } from "../components/EmptyState";
import { Modal } from "../components/Modal";
import { SecretDisplay } from "../components/SecretDisplay";
import { useAsync } from "../hooks/useAsync";
import { api } from "../services/api";
import { formatTimestamp } from "../services/format";
import { inviteLink } from "../services/invites";
import { useToast } from "../services/toast";
import type { Invite, InviteCreated } from "../types/api";

const STATUS: Record<Invite["status"], { label: string; pill: string }> = {
  active: { label: "Waiting", pill: "pill--success" },
  used: { label: "Used", pill: "pill--muted" },
  expired: { label: "Expired", pill: "pill--muted" },
  revoked: { label: "Cancelled", pill: "pill--muted" },
};

export function InvitesPage() {
  const toast = useToast();
  const { data, error, loading, reload } = useAsync(() => api.listInvites(), []);
  const [createOpen, setCreateOpen] = useState(false);
  const [note, setNote] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [created, setCreated] = useState<InviteCreated | null>(null);

  const create = async (event: FormEvent) => {
    event.preventDefault();
    setSubmitting(true);
    try {
      setCreated(await api.createInvite(note.trim() || null));
      setCreateOpen(false);
      setNote("");
      reload();
    } catch (err) {
      toast.show("error", "Could not create the invite", (err as Error).message);
    } finally {
      setSubmitting(false);
    }
  };

  const cancel = async (invite: Invite) => {
    try {
      await api.revokeInvite(invite.id);
      toast.show("success", "Invite cancelled", "Its link no longer works.");
      reload();
    } catch (err) {
      toast.show("error", "Could not cancel the invite", (err as Error).message);
    }
  };

  const columns: Column<Invite>[] = [
    { key: "note", header: "For", cell: (row) => <span className="strong">{row.note || "No note"}</span> },
    {
      key: "status",
      header: "Status",
      width: "120px",
      cell: (row) => <span className={`pill ${STATUS[row.status].pill}`}>{STATUS[row.status].label}</span>,
    },
    { key: "used_by", header: "Joined as", cell: (row) => row.used_by ?? "—" },
    { key: "expires", header: "Expires", width: "180px", cell: (row) => <span className="cell-nowrap">{formatTimestamp(row.expires_at)}</span> },
    {
      key: "actions",
      header: "",
      align: "right",
      cell: (row) =>
        row.status === "active" && (
          <Button size="sm" variant="danger" onClick={() => void cancel(row)}>
            <ShieldOff size={14} />
            Cancel invite
          </Button>
        ),
    },
  ];

  return (
    <>
      <TopBar title="Invites" description="Choose who can create an account." onRefresh={reload} loading={loading} />
      <div className="page">
        <section className="card">
          <header className="card__header">
            <div>
              <h2>Invite links</h2>
              <p className="muted small">Each link creates one account and stops working after 7 days.</p>
            </div>
            <Button variant="primary" size="md" onClick={() => setCreateOpen(true)}>
              <Plus size={14} />
              Create invite
            </Button>
          </header>
          {error ? (
            <div className="form__error">{error.message}</div>
          ) : (
            <DataTable
              columns={columns}
              data={data?.data ?? []}
              rowKey={(row) => row.id}
              isLoading={loading}
              emptyState={<EmptyState title="No invites yet" description="Create one and send the link to the person you want to add." />}
            />
          )}
        </section>
      </div>

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create invite" size="sm">
        <form onSubmit={(event) => void create(event)} className="form">
          <label className="form-field">
            <span className="form-field__label">Who is it for? (optional)</span>
            <input className="form-field__input" autoFocus maxLength={120} value={note} onChange={(event) => setNote(event.target.value)} />
          </label>
          <div className="form__actions">
            <Button variant="ghost" type="button" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button variant="primary" type="submit" disabled={submitting}>
              {submitting ? "Creating…" : "Create invite"}
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(created)}
        onClose={() => setCreated(null)}
        title="Invite created"
        size="sm"
        footer={
          <div className="modal__footer-actions">
            <Button variant="secondary" onClick={() => setCreated(null)}>
              I have copied the link
            </Button>
          </div>
        }
      >
        {created && (
          <SecretDisplay
            label={created.note ? `Link for ${created.note}` : "Invite link"}
            secret={inviteLink(created.token)}
            warning="Copy this link now. It cannot be shown again. Anyone who has it can create one account."
          />
        )}
      </Modal>
    </>
  );
}
