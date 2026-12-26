import type { ReactNode } from 'react'

function Space({ children }: { children: string }) {
  return <span className="mx-0.5 rounded-[3px] bg-primary px-[5px] py-px text-white">{children}</span>
}

function Meaning({ name, colour, children }: { name: string; colour: string; children: ReactNode }) {
  return (
    <p className="flex items-baseline gap-2.5">
      <span className={`w-9 flex-none font-bold ${colour}`}>{name}</span>
      <span>{children}</span>
    </p>
  )
}

/** The made-up example next to the upload form. */
export function ExamplePage() {
  return (
    <aside
      aria-label="Example of a checked page"
      className="flex min-w-0 flex-[1_1_440px] flex-col overflow-hidden bg-primary px-[clamp(20px,4vw,56px)] pt-14"
    >
      <div className="flex flex-1 flex-col gap-5 bg-white px-[clamp(24px,4vw,52px)] pt-13 pb-16 font-document text-[21px]/[1.75]">
        <p className="mb-2 text-center text-[26px] font-bold">Services agreement</p>
        <p className="text-[23px] font-bold">3. Services</p>
        <p>The Supplier shall (a)<Space>°</Space>deliver the services on time.</p>
        <p className="text-[23px] font-bold">4. Fees and payment</p>
        <p>
          The Client shall pay the fees set out in Schedule<Space>°</Space>2 within thirty (30)<Space>°</Space>days of
          each invoice.<Space>··</Space>Late payments carry interest.
        </p>
        <p>
          The first invoice is due on 5<Space>°</Space>January 2027, as described in{' '}
          <span className="underline decoration-flag decoration-[3px] underline-offset-[5px]">clause 9</span>.
        </p>
        <div className="flex flex-col gap-2 border-t border-divider pt-4.5 font-sans text-[15px]/normal">
          <Meaning name="Fix" colour="text-primary">You approve it and we make the change.</Meaning>
          <Meaning name="Flag" colour="text-flag">It needs your judgement, so you decide.</Meaning>
        </div>
      </div>
    </aside>
  )
}
