# 🧩 Components Deep Dive

## Enemy Component (enemy.rs:4-19)

### Core Structure
```rust
pub struct Enemy {
    pub speed: f32,        // Movement speed along path
    pub path_index: usize, // Current path segment
    pub reward: u32,       // Money gained when killed
}
```

### Wave Scaling System
The `Enemy::for_wave()` method implements natural difficulty progression:

- **Wave 1**: speed=55.0, reward=10
- **Wave 2**: speed=60.0, reward=12  
- **Wave 3**: speed=65.0, reward=14

**Formula**:
- Speed: `50.0 + (wave * 5.0)`
- Reward: `8 + (wave * 2)`

### Health Integration
Enemy health scales separately via `Enemy::health_for_wave()`:
- **Wave 1**: 75 health
- **Wave 2**: 100 health  
- **Wave 3**: 125 health

**Formula**: `50.0 + (wave * 25.0)`

## PathProgress Component (enemy.rs:42-68)

### Purpose
Tracks enemy movement along dynamically generated paths using normalized progress.

```rust
#[derive(Component)]
pub struct PathProgress {
    pub current: f32, // 0.0 to 1.0 progress along path
}

impl PathProgress {
    pub fn advance(&mut self, amount: f32) {
        self.current = (self.current + amount).clamp(0.0, 1.0);
    }
    
    pub fn is_complete(&self) -> bool {
        self.current >= 1.0
    }
}
```

### Key Benefits
- **Normalized Range**: 0.0-1.0 simplifies calculations
- **Bounds Safety**: `clamp()` prevents overflow errors
- **Clear API**: Descriptive method names

## Tower Component (tower.rs:3-20)

### Combat Statistics
```rust
pub struct Tower {
    pub damage: f32,    // Damage per projectile
    pub range: f32,     // Detection range for enemies
    pub fire_rate: f32, // Shots per second
    pub last_shot: f32, // Time tracking for rate limiting
}
```

### Default Values
- **Damage**: 10.0 (balanced for Wave 1 enemies)
- **Range**: 100.0 (reasonable coverage area)
- **Fire Rate**: 1.0 (1 shot per second)

## Health Component (health.rs)

### Shared Damage System
The Health component is used across multiple entity types:
- **Enemies**: Receive damage from projectiles
- **Potentially Towers**: For future destructible tower mechanics

### Integration Points
- **collision_system**: Applies damage when projectiles hit
- **enemy_cleanup_system**: Removes entities when health ≤ 0
- **UI systems**: May display health bars

## Projectile Component (projectile.rs)

### Combat Mechanics
Handles tower ammunition with:
- **Target tracking**: Moves toward specific enemy
- **Damage values**: Carries tower's damage amount
- **Lifetime management**: Automatic cleanup on impact or timeout

## System Interactions

### Component Usage Patterns
1. **enemy_spawning_system** creates Enemy + Health + PathProgress entities
2. **tower_placement_system** creates Tower entities  
3. **enemy_movement_system** updates PathProgress components
4. **tower_targeting_system** queries Tower components for range checks
5. **collision_system** reads Projectile damage and modifies Health
6. **enemy_cleanup_system** queries Health to remove dead entities

### Data Flow
```
Wave Manager → Enemy Creation → PathProgress Updates → 
Tower Targeting → Projectile Spawn → Collision → Health Reduction → Cleanup
```

## Testing Coverage

### Component Tests (tests/enemy_tests.rs)
```rust
#[test]
fn test_enemy_creation() {
    let enemy = Enemy::default();
    assert_eq!(enemy.speed, 50.0);
    assert_eq!(enemy.path_index, 0);
    assert_eq!(enemy.reward, 10);
}

#[test]
fn test_enemy_wave_scaling() {
    let wave_2_enemy = Enemy::for_wave(2);
    assert_eq!(wave_2_enemy.speed, 60.0);    // 50.0 + (2 * 5.0)
    assert_eq!(wave_2_enemy.reward, 12);     // 8 + (2 * 2)
}
```

### Integration Tests
- **enemy_movement_tests.rs**: PathProgress integration
- **tower_tests.rs**: Tower component behavior
- **health_tests.rs**: Damage system validation

The component architecture demonstrates excellent ECS design principles with focused responsibility, composability, and clear data relationships.

---
*Part of Tower Defense Wiki*