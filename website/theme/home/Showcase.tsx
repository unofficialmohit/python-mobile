import { getCustomMDXComponent, Link } from '@rspress/core/theme-original';

import Samples from '../../fragments/samples.mdx';

/** One Python function, and the call to it in every language. */
export function Showcase() {
  return (
    <section className="dw-showcase">
      <div className="dw-showcase__text">
        <h2>Write Python. Call it from your app.</h2>
        <p>
          Put a Python file into your app and call its functions. Text, numbers, lists and dictionaries convert both
          ways, and a Python exception becomes an error in your language.
        </p>
        <Link href="/guide/calling-python">How calls work</Link>
      </div>
      <div className="dw-showcase__code rp-doc">
        <Samples components={getCustomMDXComponent()} />
      </div>
    </section>
  );
}
