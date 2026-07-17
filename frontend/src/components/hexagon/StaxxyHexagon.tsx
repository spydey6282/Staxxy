/**
 * StaxxyHexagon — the animated centerpiece.
 * States: idle (breathing), listening (mic amplitude), thinking (orbiting shimmer),
 * speaking (voice amplitude), sleeping (dim).
 */
import { motion } from 'motion/react'
import { useAgentStore } from '../../stores/agent'

const HEX = 'M50 4 L89.5 27 L89.5 73 L50 96 L10.5 73 L10.5 27 Z'
const HEX_INNER = 'M50 22 L74.5 36 L74.5 64 L50 78 L25.5 64 L25.5 36 Z'

interface Props {
  size?: number
  className?: string
}

const stateColors: Record<string, { stroke: string; glow: number }> = {
  idle: { stroke: '#a855f7', glow: 0.5 },
  listening: { stroke: '#c084fc', glow: 0.8 },
  thinking: { stroke: '#d8b4fe', glow: 0.7 },
  speaking: { stroke: '#c084fc', glow: 1 },
  sleeping: { stroke: '#6d28d9', glow: 0.15 },
}

export function StaxxyHexagon({ size = 220, className }: Props) {
  const state = useAgentStore((s) => s.state)
  const amplitude = useAgentStore((s) => s.amplitude)
  const { stroke, glow } = stateColors[state] ?? stateColors.idle

  const audioReactive = state === 'speaking' || state === 'listening'
  const scale = audioReactive ? 1 + amplitude * 0.13 : 1
  const glowNow = audioReactive ? glow * (0.5 + amplitude * 0.9) : glow

  return (
    <div
      className={className}
      style={{ width: size, height: size, position: 'relative' }}
      data-state={state}
      data-testid="staxxy-hexagon"
    >
      {/* Ambient glow */}
      <motion.div
        style={{
          position: 'absolute',
          inset: '8%',
          borderRadius: '50%',
          filter: 'blur(28px)',
          background: `radial-gradient(circle, ${stroke}, transparent 70%)`,
        }}
        animate={
          state === 'idle'
            ? { opacity: [0.25, 0.5, 0.25] }
            : state === 'sleeping'
              ? { opacity: 0.08 }
              : { opacity: 0.28 + glowNow * 0.45 }
        }
        transition={
          state === 'idle'
            ? { duration: 3.6, repeat: Infinity, ease: 'easeInOut' }
            : { duration: 0.12 }
        }
      />

      <motion.svg
        viewBox="0 0 100 100"
        width={size}
        height={size}
        style={{ position: 'relative', display: 'block' }}
        animate={
          state === 'idle'
            ? { scale: [1, 1.035, 1] }
            : state === 'sleeping'
              ? { scale: 0.96 }
              : { scale }
        }
        transition={
          state === 'idle'
            ? { duration: 3.6, repeat: Infinity, ease: 'easeInOut' }
            : { type: 'spring', stiffness: 320, damping: 26 }
        }
      >
        <defs>
          <linearGradient id="hexGrad" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#d8b4fe" />
            <stop offset="55%" stopColor="#a855f7" />
            <stop offset="100%" stopColor="#7c3aed" />
          </linearGradient>
        </defs>

        {/* Outer hexagon */}
        <motion.path
          d={HEX}
          fill="rgba(124, 58, 237, 0.05)"
          stroke="url(#hexGrad)"
          strokeWidth={2.4}
          strokeLinejoin="round"
          style={{ filter: `drop-shadow(0 0 ${5 + glowNow * 11}px ${stroke})` }}
          animate={{ opacity: state === 'sleeping' ? 0.4 : 1 }}
        />

        {/* Thinking: orbiting dash shimmer on a mid hexagon */}
        {state === 'thinking' && (
          <motion.path
            d={HEX}
            fill="none"
            stroke="#e9d5ff"
            strokeWidth={1.6}
            strokeLinejoin="round"
            strokeDasharray="14 262"
            strokeLinecap="round"
            animate={{ strokeDashoffset: [0, -276] }}
            transition={{ duration: 1.5, repeat: Infinity, ease: 'linear' }}
            style={{ filter: 'drop-shadow(0 0 6px #e9d5ff)' }}
          />
        )}

        {/* Listening: expanding rings */}
        {state === 'listening' && (
          <>
            {[0, 1].map((i) => (
              <motion.path
                key={i}
                d={HEX}
                fill="none"
                stroke={stroke}
                strokeWidth={1}
                strokeLinejoin="round"
                initial={{ scale: 1, opacity: 0.55 }}
                animate={{ scale: 1.22, opacity: 0 }}
                transition={{
                  duration: 1.8,
                  repeat: Infinity,
                  delay: i * 0.9,
                  ease: 'easeOut',
                }}
                style={{ transformOrigin: '50% 50%' }}
              />
            ))}
          </>
        )}

        {/* Inner core */}
        <motion.path
          d={HEX_INNER}
          fill="url(#hexGrad)"
          strokeLinejoin="round"
          animate={
            state === 'sleeping'
              ? { opacity: 0.25, scale: 0.9 }
              : state === 'idle'
                ? { opacity: [0.75, 0.95, 0.75], scale: 1 }
                : { opacity: 0.8 + glowNow * 0.2, scale: audioReactive ? 1 + amplitude * 0.2 : 1 }
          }
          transition={
            state === 'idle'
              ? { duration: 3.6, repeat: Infinity, ease: 'easeInOut' }
              : { type: 'spring', stiffness: 380, damping: 22 }
          }
          style={{ transformOrigin: '50% 50%' }}
        />

        {/* Speaking: equalizer bars inside the core */}
        {state === 'speaking' && (
          <g>
            {[38, 46, 54, 62].map((x, i) => {
              const h = 6 + amplitude * 16 * (i % 2 === 0 ? 0.75 : 1.15)
              return (
                <rect
                  key={x}
                  x={x - 1.6}
                  y={50 - h / 2}
                  width={3.2}
                  height={h}
                  rx={1.6}
                  fill="#0a0a0f"
                  opacity={0.85}
                />
              )
            })}
          </g>
        )}

        {/* Sleeping: zzz */}
        {state === 'sleeping' && (
          <motion.text
            x="63"
            y="35"
            fontSize="11"
            fill="#a78bfa"
            fontFamily="inherit"
            animate={{ opacity: [0.2, 0.7, 0.2], y: [37, 32, 37] }}
            transition={{ duration: 3, repeat: Infinity }}
          >
            z z
          </motion.text>
        )}
      </motion.svg>
    </div>
  )
}
