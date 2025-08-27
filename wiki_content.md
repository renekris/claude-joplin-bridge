# Tower Defense Wiki - Complete Project Breakdown

## Main Navigation Hub Content

### 🎯 Project Overview
- Current Status: Phase 1+ Complete (Full Combat System)
- Tech Stack: Bevy 0.16 + Rust 1.89.0
- Architecture: Entity-Component-System (ECS)
- Test Coverage: 20+ test files with TDD approach

### 🏗️ Core Architecture
- **ECS Pattern**: Clean separation of data (Components) and behavior (Systems)
- **System Ordering**: Input → UI → Gameplay with critical dependencies
- **Resource Management**: Global state + per-entity components
- **Plugin Architecture**: Modular systems (Debug, Rendering, Pause)

### 🧩 Components (Data Structures)
1. **Enemy Component** (enemy.rs:4-19)
   - Properties: speed, path_index, reward
   - Wave scaling: Enemy::for_wave(wave_number)
   - Health scaling: Wave 1=75hp, Wave 2=100hp, etc.

2. **Tower Component** (tower.rs:3-20)
   - Properties: damage (10.0), range (100.0), fire_rate (1.0)
   - Targeting and firing mechanics

3. **PathProgress Component** (enemy.rs:42-68)
   - Tracks movement along path (0.0 to 1.0)
   - Methods: advance(), is_complete()

### ⚙️ Systems (Game Logic)
1. **Combat Chain** (main.rs:132-136)
   - tower_targeting_system → projectile_spawning_system
   - projectile_movement_system → collision_system
   - Critical order prevents race conditions

2. **Enemy Management** (main.rs:138-144)
   - path_generation_system (BEFORE spawning)
   - enemy_spawning_system → enemy_movement_system
   - enemy_cleanup_system

3. **UI Systems** (main.rs:97-116)
   - Interaction systems (buttons, selection)
   - Update systems (displays, tooltips)

### 🎮 Game Mechanics
- **Wave Progression**: Manual triggering with dynamic path generation
- **Combat Flow**: Tower → Target → Projectile → Collision → Damage → Cleanup
- **Economic System**: Money earned from enemy elimination
- **Controls**: SPACE (spawn), ESC (pause), F1-F4 (debug)

### 🧪 Testing Framework
- **Component Tests**: enemy_tests.rs, tower_tests.rs, etc.
- **Integration Tests**: path_generation_tests.rs, integration_tests.rs
- **Performance Tests**: dense_grid_performance.rs
- **Current Status**: 1 failing test in economy_tests.rs

### 💡 Key Learning Patterns
- **Ownership & Borrowing**: Safe concurrent access with Query parameters
- **Type Safety**: Strong component typing prevents errors
- **Performance**: Strategic optimization (Cargo.toml profiles)
- **Modular Design**: Clean separation of concerns

## Detailed Section Notes

### Components Deep Dive

#### Enemy Component Analysis
```rust
pub struct Enemy {
    pub speed: f32,        // Movement speed (50.0 + wave * 5.0)
    pub path_index: usize, // Current path segment
    pub reward: u32,       // Money gained when killed (8 + wave * 2)
}

impl Enemy {
    pub fn for_wave(wave_number: u32) -> Self {
        let wave = wave_number.max(1);
        Self {
            speed: 50.0 + (wave as f32 * 5.0),
            path_index: 0,
            reward: 8 + (wave * 2),
        }
    }
}
```

**Key Insights:**
- Wave scaling provides natural difficulty progression
- Reward scaling encourages player progression
- Simple data structure with focused responsibility

#### PathProgress Component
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

**Key Insights:**
- Normalized progress (0.0-1.0) simplifies calculations
- Built-in bounds checking prevents errors
- Clear API with descriptive method names

### Systems Deep Dive

#### Combat Systems Chain
The combat system demonstrates critical system ordering:

1. **Tower Targeting System**
   - Finds enemies within range
   - Selects closest to path end
   - Updates tower's target reference

2. **Projectile Spawning System**  
   - Creates projectiles from towers with targets
   - Sets initial position and velocity
   - Manages firing rate cooldowns

3. **Projectile Movement System**
   - Updates projectile positions
   - Handles projectile lifetime
   - Removes projectiles that miss

4. **Collision System**
   - Detects projectile-enemy intersections
   - Applies damage to enemy health
   - Removes both projectile and enemy if needed

**Critical Dependencies:**
- Tower targeting MUST complete before projectile spawning
- Projectile movement MUST complete before collision detection
- Each system depends on the previous system's state changes

### Testing Insights

#### Test-Driven Development Pattern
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

**Testing Strategy:**
- Unit tests for individual components
- Integration tests for system interactions
- Performance tests for optimization verification
- Property-based testing for edge cases

## File Structure Breakdown

```
src/
├── main.rs                 # System registration and ordering
├── components/
│   ├── enemy.rs           # Enemy + PathProgress components
│   ├── tower.rs           # Tower combat component
│   ├── projectile.rs      # Projectile component
│   ├── health.rs          # Shared health component
│   └── position.rs        # Position utilities
├── resources/
│   ├── economy.rs         # Money/resource management
│   ├── game_state.rs      # Overall game progression
│   ├── wave_manager.rs    # Wave spawning logic
│   └── path_generation.rs # Pathfinding algorithms
├── systems/
│   ├── enemy_system.rs    # Enemy behavior systems
│   ├── tower_system.rs    # Tower behavior systems
│   ├── combat_system.rs   # Combat interaction systems
│   ├── input_system.rs    # Player input handling
│   ├── ui_system.rs       # UI management systems
│   └── debug_ui/          # Debug interface systems
└── utils/
    ├── math.rs            # Mathematical utilities
    └── path_finding.rs    # Pathfinding helpers
```

## Cross-References and Links

- **Components** link to **Systems** that use them
- **Systems** reference **Resources** they depend on
- **Game Mechanics** connect to implementing **Systems**
- **Testing** notes reference tested **Components/Systems**
- **Architecture** principles demonstrated throughout codebase

This wiki structure provides comprehensive documentation with clear navigation paths and cross-references for understanding the complete tower defense implementation.