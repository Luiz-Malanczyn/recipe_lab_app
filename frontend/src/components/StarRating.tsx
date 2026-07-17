type Props = {
  value: number
  onChange?: (score: number) => void
  size?: number
}

export default function StarRating({ value, onChange, size = 18 }: Props) {
  const readonly = !onChange
  return (
    <span className={'star-rating' + (readonly ? ' readonly' : '')}>
      {[1, 2, 3, 4, 5].map((score) => (
        <button
          key={score}
          type="button"
          className={score <= value ? 'filled' : ''}
          style={{ fontSize: size }}
          disabled={readonly}
          onClick={() => onChange?.(score)}
          aria-label={`${score} estrela${score > 1 ? 's' : ''}`}
        >
          {score <= value ? '★' : '☆'}
        </button>
      ))}
    </span>
  )
}
