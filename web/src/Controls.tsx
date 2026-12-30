/** Product, week, margin and leftover cost. All views share them. Copyright (c) 2026 Mohammed Aflah. MIT Licence. */
import { useEffect, useState } from 'react';
import type { Product } from './types';
import { percent, sentence } from './words';

const label = (product: Product) => `${product.code} ${sentence(product.name)}`;

interface ProductProps {
  products: Product[];
  product: Product;
  choose: (code: string) => void;
}

export function ProductField({ products, product, choose }: ProductProps) {
  const [text, setText] = useState(label(product));
  useEffect(() => setText(label(product)), [product]);

  const typed = (value: string) => {
    setText(value);
    const code = value.trim().split(' ')[0].toUpperCase();
    if (products.some((p) => p.code === code)) choose(code);
  };

  return (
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
  );
}

export interface Costs {
  margin: number;
  setMargin: (value: number) => void;
  leftover: number;
  setLeftover: (value: number) => void;
}

export const CostFields = ({ margin, setMargin, leftover, setLeftover }: Costs) => (
  <>
    <Slider name="Margin" help="Kept from each sale, as a share of the price" value={margin} set={setMargin} />
    <Slider
      name="Leftover cost"
      help="Lost on each unsold unit, as a share of the price"
      value={leftover}
      set={setLeftover}
    />
  </>
);

function Slider({ name, help, value, set }: { name: string; help: string; value: number; set: (v: number) => void }) {
  return (
    <label>
      <span className="name">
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
