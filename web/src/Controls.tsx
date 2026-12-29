/** Product, margin and leftover cost. They apply to everything below. Copyright (c) 2026 Mohammed Aflah. MIT. */
import { useEffect, useState } from 'react';
import type { Product } from './types';
import { percent, sentence } from './words';

interface Props {
  products: Product[];
  product: Product;
  choose: (code: string) => void;
  margin: number;
  setMargin: (value: number) => void;
  leftover: number;
  setLeftover: (value: number) => void;
}

const label = (product: Product) => `${product.code} ${sentence(product.name)}`;

export function Controls({ products, product, choose, margin, setMargin, leftover, setLeftover }: Props) {
  const [text, setText] = useState(label(product));
  useEffect(() => setText(label(product)), [product]);

  const typed = (value: string) => {
    setText(value);
    const code = value.trim().split(' ')[0].toUpperCase();
    if (products.some((p) => p.code === code)) choose(code);
  };

  return (
    <div className="controls">
      <label>
        Product
        <input
          list="products"
          value={text}
          onChange={(event) => typed(event.target.value)}
          onFocus={(event) => event.target.select()}
          onBlur={() => setText(label(product))}
          placeholder="Type a name or code"
        />
        <datalist id="products">
          {products.map((p) => (
            <option key={p.code} value={label(p)} />
          ))}
        </datalist>
      </label>
      <Slider name="Margin" help="Kept from each sale, as a share of the price" value={margin} set={setMargin} />
      <Slider
        name="Leftover cost"
        help="Lost on each unsold unit, as a share of the price"
        value={leftover}
        set={setLeftover}
      />
    </div>
  );
}

function Slider({ name, help, value, set }: { name: string; help: string; value: number; set: (v: number) => void }) {
  return (
    <label>
      <span>
        {name} <output>{percent(value)}</output>
      </span>
      <input
        type="range"
        min={0.05}
        max={0.9}
        step={0.05}
        value={value}
        onChange={(event) => set(Number(event.target.value))}
      />
      <small>{help}</small>
    </label>
  );
}
