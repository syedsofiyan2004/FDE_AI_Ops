import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, it, vi } from "vitest";

import { adminApi, type CurrentUser, type KnowledgeBaseSummary, type RevisionDetail } from "@/features/admin/api";
import { KnowledgeBasePage } from "@/features/admin/KnowledgePage";

const created = "2026-12-14T09:00:00Z";
const author: CurrentUser = {
  id: "author-id", username: "author", display_name: "Author", disabled: false, bundles: ["prompt_manager"],
  permissions: ["knowledge:read", "knowledge:write", "knowledge:approve", "knowledge:publish", "playground:run"],
  expires_at: created,
};
const reviewer: CurrentUser = { ...author, id: "reviewer-id", username: "reviewer" };
const base: KnowledgeBaseSummary = {
  id: "base", key: "business-policies", name: "Business policies", description: "", published_revision: null,
  published_revision_id: null, latest_revision: 1, documents: 1, awaiting_review: 1, revoked_in_published: 0,
  created_at: created, updated_at: created,
};
const revision: RevisionDetail = {
  id: "rev-1", version: 1, status: "in_review", source_version: null, change_note: "", created_by: "author-id",
  created_at: created, submitted_at: created, published_at: null, manifest_sha256: "a".repeat(64), document_count: 1,
  members: [{
    document_id: "doc", document_key: "travel-policy", document_version_id: "dv", document_version: 1,
    title: "Travel and Expense Policy", effective_from: "2026-01-01", precedence: 100, chunk_count: 12, revoked: false,
    findings: {},
  }],
  contributors: [{ user_id: "author-id", username: "author", reason: "created" }],
  review: null, base_published_revision_id: null, base_published_version: null, published_by: null,
  embedding_complete: true, duplicate_section_refs: [], revoked_members: 0,
};

function stub() {
  vi.spyOn(adminApi, "knowledgeBases").mockResolvedValue([base]);
  vi.spyOn(adminApi, "revisions").mockResolvedValue([revision]);
  vi.spyOn(adminApi, "knowledgeDocuments").mockResolvedValue([]);
  vi.spyOn(adminApi, "revision").mockResolvedValue(revision);
}

afterEach(() => {
  vi.restoreAllMocks();
  window.history.replaceState(null, "", "/");
});

it("does not offer approval to a contributor and explains why", async () => {
  stub();
  render(<KnowledgeBasePage baseKey="business-policies" user={author} />);
  expect(await screen.findByText("Needs an independent reviewer")).toBeVisible();
  expect(screen.queryByRole("button", { name: "Approve" })).not.toBeInTheDocument();
  expect(screen.getByRole("link", { name: /Test in Playground/ })).toHaveAttribute(
    "href", "/admin/playground?knowledge=business-policies&knowledgeRevision=1",
  );
});

it("lets an independent reviewer approve the exact content fingerprint with a note", async () => {
  stub();
  const review = vi.spyOn(adminApi, "reviewRevision").mockResolvedValue({ ...revision, status: "approved" });
  render(<KnowledgeBasePage baseKey="business-policies" user={reviewer} />);
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: "Approve" }));
  const dialog = within(screen.getByRole("dialog"));
  expect(dialog.getByRole("button", { name: "Approve revision" })).toBeDisabled();
  await user.type(dialog.getByLabelText("Change note"), "Checked against the source policy");
  await user.click(dialog.getByRole("button", { name: "Approve revision" }));
  expect(review).toHaveBeenCalledWith("business-policies", 1, true, "a".repeat(64), "Checked against the source policy", []);
});

it("requires the synthetic-content attestation before uploading", async () => {
  stub();
  const upload = vi.spyOn(adminApi, "uploadDocument");
  render(<KnowledgeBasePage baseKey="business-policies" user={author} />);
  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: /Upload document/ }));
  const dialog = within(screen.getByRole("dialog"));
  await user.upload(dialog.getByLabelText("File"), new File(["# Policy\n\nText"], "travel-policy.md", { type: "text/markdown" }));
  expect(dialog.getByLabelText("Document key")).toHaveValue("travel-policy");
  expect(dialog.getByRole("button", { name: /Upload$/ })).toBeDisabled();
  await user.click(dialog.getByRole("checkbox"));
  expect(dialog.getByRole("button", { name: /Upload$/ })).toBeEnabled();
  expect(upload).not.toHaveBeenCalled();
});
