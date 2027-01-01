import { useEffect, useMemo, useState } from 'react';
import { Link2Off, PencilLine } from 'lucide-react';

import { DOC, FIELD_LABEL, NATURE_LABEL, productStatus } from '../../lib/status.js';
import { fmtMoney, fmtQty, fmtRate, fmtSigned } from '../../lib/format.js';
import { poLineOptions, lineNo } from '../../lib/comparison.js';
import { EDITABLE_FIELDS, validateField } from '../../lib/revisions.js';

import { Badge, DocTag } from '../../components/ui/Badge.jsx';
import Button from '../../components/ui/Button.jsx';
import Modal from '../../components/ui/Modal.jsx';

/* ------------------------------------------------ line markers */

export function LineMarkers({ type, origins, ctx }) {
  const saved = origins
    .map((o) => ctx.savedCorrections?.[type]?.[String(o)])
    .filter(Boolean);
  const pending = origins.some((o) => ctx.touched.has(`${type}:${o}`));
  return (
    <>
      {origins.length > 1 && (
        <Badge tone="info" dot={false} title={`Original lines ${origins.map((o) => o + 1).join(', ')} merged`}>
          Merged </Badge>
      )}
      {saved.length > 0 && (
        <Badge
          tone="edit"
          dot={false}
          title={saved.map((f) => Object.entries(f).map(([k, v]) => `${FIELD_LABEL[k] || k} = ${v ?? '(empty)'}`).join(', ')).join('; ')}
        >
          Corrected
        </Badge>
      )}
      {pending && (
        <Badge tone="edit" title="Change not saved yet">
          Changed
        </Badge>
      )}
    </>
  );
}

/* ---------------------------------------------- review actions */

/* "Assign to a PO line" list, for the lines of the DN and the invoice. */
export function AssignSelect({ type, origins, ctx, suggested, currentPo }) {
  const options = useMemo(() => poLineOptions(ctx.comparison), [ctx.comparison]);
  if (!origins.length || type === 'PO') return null;
  return (
    <select
      className="select select-sm"
      value=""
      onChange={(e) => {
        if (e.target.value === '') return;
        ctx.addOp({ kind: 'assign', doc: type, srcs: origins, po: Number(e.target.value) });
      }}
      title="Match this line with a line of the purchase order"
    >
      <option value="">{currentPo !== undefined ? 'Move to…' : 'Assign to…'}</option>
      {options.map((o) => (
        <option key={o.origin} value={o.origin} disabled={o.origin === currentPo}>
          {o.origin === suggested ? '★ ' : ''}
          {o.label.length > 70 ? `${o.label.slice(0, 70)}…` : o.label}
        </option>
      ))}
    </select>
  );
}

export function LineActions({ type, origins, line, ctx, canDetach, suggested, currentPo }) {
  const editable = origins.length === 1;
  return (
    <div className="line-actions">
      {editable && (
        <Button
          size="xs"
          variant="ghost"
          icon={PencilLine}
          title="Correct a value"
          onClick={() => ctx.openCorrection({ type, origin: origins[0], line })}
        />
      )}
      {type !== 'PO' && (
        <AssignSelect type={type} origins={origins} ctx={ctx} suggested={suggested} currentPo={currentPo} />
      )}
      {type !== 'PO' && canDetach && origins.length > 0 && (
        <Button
          size="xs"
          variant="ghost"
          icon={Link2Off}
          title="Detach: leave this line without a match"
          onClick={() => ctx.addOp({ kind: 'detach', doc: type, srcs: origins })}
        />
      )}
    </div>
  );
}

/* ------------------------------------------------- table of lines */

const NUM_COLS = [
  ['quantity', 'Qty', fmtQty],
  ['unit', 'Unit', (v) => v || '—'],
  ['unitPrice', 'Unit price', fmtMoney],
  ['discountRate', 'Disc. %', fmtRate],
  ['amount', 'Amount', fmtMoney],
];

/* rows: [{ key, type, origins, line, status?, badFields?: Set, actions?, ghost? }] */
export function LineTable({ rows, ctx, showType = true, showStatus = false, showActions = true, empty }) {
  if (!rows.length) return <div className="table-empty">{empty || 'No line.'}</div>;
  return (
    <div className="table-scroll">
      <table className="table table-lines">
        <thead>
          <tr>
            {showType && <th className="col-doc">Doc</th>}
            <th className="col-no">Line</th>
            <th>Reference</th>
            <th>Description</th>
            {NUM_COLS.map(([f, label]) => (
              <th key={f} className={f === 'unit' ? '' : 'text-right'}>{label}</th>
            ))}
            {showStatus && <th>Status</th>}
            {showActions && <th className="col-actions" />}
          </tr>
        </thead>
        <tbody>
          {rows.map((r) =>
            r.ghost ? (
              <tr key={r.key} className={`row-ghost row-ghost-${r.ghost.tone}`}>
                {showType && <td><DocTag type={r.type} size="sm" /></td>}
                <td colSpan={7 + (showStatus ? 1 : 0)} className="ghost-cell">
                  <strong>{r.ghost.title}</strong> {r.ghost.text}
                </td>
                {showActions && <td>{r.ghost.action}</td>}
              </tr>
            ) : (
              <tr key={r.key} className={ctx.touched && r.origins.some((o) => ctx.touched.has(`${r.type}:${o}`)) ? 'row-pending' : ''}>
                {showType && <td><DocTag type={r.type} size="sm" /></td>}
                <td className="mono text-muted">{r.origins.map(lineNo).join('+') || '—'}</td>
                <td className={`mono ${r.badFields?.has('reference') ? 'cell-bad' : ''}`}>{r.line.reference || '—'}</td>
                <td className="cell-description">
                  <span>{r.line.description || '—'}</span>
                  <LineMarkers type={r.type} origins={r.origins} ctx={ctx} />
                </td>
                {NUM_COLS.map(([f, , fmt]) => (
                  <td key={f} className={`${f === 'unit' ? '' : 'text-right mono'} ${r.badFields?.has(f) ? 'cell-bad' : ''}`}>
                    {fmt(r.line[f])}
                  </td>
                ))}
                {showStatus && <td>{r.status}</td>}
                {showActions && <td>{r.actions}</td>}
              </tr>
            ),
          )}
        </tbody>
      </table>
    </div>
  );
}

/* ---------------------------------------- comparison field by field */

function fmtField(field, v) {
  if (field === 'quantity') return fmtQty(v);
  if (field === 'discountRate') return fmtRate(v);
  return fmtMoney(v);
}

export function AxesTable({ axes, left, right }) {
  return (
    <table className="table table-compact">
      <thead>
        <tr>
          <th>Field</th>
          <th className="text-right">{left}</th>
          <th className="text-right">{right}</th>
          <th className="text-right">Gap</th>
          <th className="text-right">Tolerance</th>
          <th>Result</th>
        </tr>
      </thead>
      <tbody>
        {axes.map((ax) => {
          const s = productStatus(ax.status);
          return (
            <tr key={ax.field} className={ax.status === 'mismatch' ? 'row-bad' : ''}>
              <td>{FIELD_LABEL[ax.field] || ax.field}</td>
              <td className="text-right mono">{fmtField(ax.field, ax.reference_value)}</td>
              <td className="text-right mono">{fmtField(ax.field, ax.compared_value)}</td>
              <td className="text-right mono">
                {ax.signed_gap !== undefined && ax.signed_gap !== null
                  ? fmtSigned(ax.signed_gap, (v) => fmtField(ax.field, v))
                  : '—'}
              </td>
              <td className="text-right mono text-muted">
                {ax.tolerance !== null && ax.tolerance !== undefined ? `± ${fmtField(ax.field, ax.tolerance)}` : '—'}
              </td>
              <td>
                <Badge tone={s.tone}>{s.label}</Badge>
                {ax.nature && <span className="axis-nature">{NATURE_LABEL[ax.nature] || ax.nature}</span>}
                {ax.reason && <span className="axis-reason">{ax.reason}</span>}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

/* ------------------------------------------------ correction window */

export function CorrectionModal({ target, onClose, onSubmit }) {
  const [values, setValues] = useState({});
  const [errors, setErrors] = useState({});

  useEffect(() => {
    if (!target) return;
    const init = {};
    for (const f of EDITABLE_FIELDS) init[f] = target.line?.[f] ?? '';
    setValues(init);
    setErrors({});
  }, [target]);

  if (!target) return null;
  const meta = DOC[target.type];

  function submit() {
    const errs = {};
    const changed = {};
    for (const f of EDITABLE_FIELDS) {
      const before = String(target.line?.[f] ?? '');
      const after = String(values[f] ?? '').trim();
      if (after === before.trim()) continue;
      const err = validateField(f, after);
      if (err) errs[f] = err;
      changed[f] = after;
    }
    setErrors(errs);
    if (Object.keys(errs).length) return;
    if (!Object.keys(changed).length) {
      onClose();
      return;
    }
    onSubmit(changed);
  }

  return (
    <Modal
      open
      onClose={onClose}
      title={`Correct line ${target.origin + 1} of the ${meta?.label.toLowerCase()}`}
      subtitle="Type the value as printed on the document. The checks and the comparison are calculated again when you save."
      width={640}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" onClick={submit}>
            Add the correction
          </Button>
        </>
      }
    >
      <div className="form-grid">
        {EDITABLE_FIELDS.map((f) => (
          <label key={f} className={`field ${f === 'description' ? 'field-wide' : ''}`}>
            <span className="field-label">{FIELD_LABEL[f]}</span>
            <input
              value={values[f] ?? ''}
              onChange={(e) => setValues((v) => ({ ...v, [f]: e.target.value }))}
              className={errors[f] ? 'input-error' : ''}
              inputMode={['quantity', 'unitPrice', 'discountRate', 'amount'].includes(f) ? 'decimal' : undefined}
            />
            {errors[f] && <span className="field-error">{errors[f]}</span>}
          </label>
        ))}
      </div>
      <p className="text-muted small">
        An empty field clears the value. The quantity is a whole number, the discount is between 0 and 100.
      </p>
    </Modal>
  );
}
