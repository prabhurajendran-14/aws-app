import type { ReactNode } from 'react'

type Row = { id: number; cells: ReactNode[] }

/**
 * A table that prints well: its head is repeated on every page, and a row is not cut in two.
 * On a phone each row is a block with the names beside the values. The roles keep it a table for screen readers.
 */
export function ReportTable({ name, columns, rows }: { name: string; columns: string[]; rows: Row[] }) {
  return (
    <table role="table" aria-label={name} className="w-full border-collapse text-left text-[15px] phone:block print:text-[9pt]">
      <thead role="rowgroup" className="phone:sr-only">
        <tr role="row" className="border-b-2 border-ink">
          {columns.map((column) => (
            <th key={column} role="columnheader" scope="col" className="py-2 pr-4 align-bottom font-semibold">{column}</th>
          ))}
        </tr>
      </thead>
      <tbody role="rowgroup" className="phone:block">
        {rows.map(({ id, cells }) => (
          <tr key={id} role="row" className="break-inside-avoid border-b border-divider phone:block phone:py-3">
            {cells.map((cell, index) => (
              <td
                key={columns[index]} role="cell" data-name={columns[index]}
                className="py-2 pr-4 align-top wrap-anywhere phone:flex phone:gap-3 phone:py-1 phone:pr-0 phone:before:w-20 phone:before:flex-none phone:before:font-semibold phone:before:content-[attr(data-name)]"
              >
                <div className="min-w-0">{cell}</div>
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  )
}
