import { useEffect } from 'react';
import { Award, Brain, Flame, Footprints, GraduationCap, Star, Trophy, type LucideIcon } from 'lucide-react';
import { useLocation } from 'react-router-dom';
import { systemApi } from '../api';
import { useResource } from '../hooks/useResource';
import { plural } from '../lib/format';
import type { Rewards } from '../types';

const BADGE_ICONS: Record<string, LucideIcon> = {
  first_step: Footprints,
  lesson_learned: GraduationCap,
  five_concepts: Brain,
  exam_ready: Trophy,
  perfect_score: Star,
  streak_3: Flame,
};

/** Loads the rewards again on every page change, so new points show up right away. */
function useRewards() {
  const { pathname } = useLocation();
  const rewards = useResource('rewards', systemApi.rewards);
  const { reload } = rewards;
  useEffect(() => {
    reload();
  }, [pathname, reload]);
  return rewards.data;
}

function LevelBar({ rewards }: { rewards: Rewards }) {
  const percent = Math.round((rewards.level_progress / rewards.points_per_level) * 100);
  return (
    <div
      className="level-bar"
      role="progressbar"
      aria-label={`Level ${rewards.level + 1} progress`}
      aria-valuemin={0}
      aria-valuemax={rewards.points_per_level}
      aria-valuenow={rewards.level_progress}
    >
      <span style={{ width: `${percent}%` }} />
    </div>
  );
}

/** Compact card in the sidebar: level, points and streak, visible on every page. */
export function SidebarRewards() {
  const rewards = useRewards();
  if (!rewards) return null;
  return (
    <div className="sidebar-rewards">
      <div className="sidebar-rewards-top">
        <span className="level-chip">
          <Award size={14} /> Level {rewards.level}
        </span>
        <strong>{rewards.points} pts</strong>
      </div>
      <LevelBar rewards={rewards} />
      <span className="sidebar-rewards-streak">
        <Flame size={14} /> {rewards.streak_days ? `${plural(rewards.streak_days, 'day')} in a row` : 'Study today to start a streak'}
      </span>
    </div>
  );
}

/** Full panel on the home page, with every badge. */
export function RewardsPanel() {
  const rewards = useRewards();
  if (!rewards) return null;
  const earned = rewards.badges.filter((badge) => badge.earned).length;
  const toNext = rewards.points_per_level - rewards.level_progress;

  return (
    <section className="rewards" aria-labelledby="rewards-heading">
      <div className="rewards-summary">
        <h2 id="rewards-heading">
          <Trophy size={18} /> Your rewards
        </h2>
        <div className="rewards-numbers">
          <div>
            <strong>{rewards.level}</strong>
            <span>level</span>
          </div>
          <div>
            <strong>{rewards.points}</strong>
            <span>points</span>
          </div>
          <div>
            <strong>{rewards.streak_days}</strong>
            <span>{rewards.streak_days === 1 ? 'day' : 'days'} in a row</span>
          </div>
        </div>
        <LevelBar rewards={rewards} />
        <p className="muted rewards-hint">
          {toNext} points to level {rewards.level + 1}. Earn 10 points per right answer, 50 per lesson passed and 25 per concept
          understood.
        </p>
      </div>

      <div className="rewards-badges">
        <p className="rewards-badges-title">
          Badges <span className="muted">{earned} of {rewards.badges.length}</span>
        </p>
        <ul>
          {rewards.badges.map((badge) => {
            const Icon = BADGE_ICONS[badge.id] ?? Award;
            return (
              <li key={badge.id} className={`badge${badge.earned ? ' earned' : ''}`} title={badge.description}>
                <span className="badge-icon">
                  <Icon size={18} />
                </span>
                <span className="badge-text">
                  <strong>{badge.name}</strong>
                  <span>{badge.earned ? 'Earned' : badge.description}</span>
                </span>
              </li>
            );
          })}
        </ul>
      </div>
    </section>
  );
}
