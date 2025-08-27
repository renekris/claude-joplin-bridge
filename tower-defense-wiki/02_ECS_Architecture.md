# 🏗️ ECS Architecture Overview

The tower defense game demonstrates excellent ECS (Entity-Component-System) architecture using Bevy's framework.

## 🧩 Core ECS Concepts

### Components (Pure Data)
```rust
struct Enemy { 
    speed: f32, 
    path_index: usize, 
    reward: u32 
}

struct Tower { 
    damage: f32, 
    range: f32, 
    fire_rate: f32, 
    last_shot: f32 
}

struct PathProgress { 
    current: f32  // 0.0 to 1.0 progress
}
```

### Systems (Behavior Functions)
- **Query Pattern**: Systems query entities with specific component combinations
- **Execution Order**: Critical dependencies managed through `.chain()`
- **State Filtering**: Systems run only in appropriate app states

### System Organization (main.rs:85-89)
```rust
.configure_sets(Update, (
    GameSystemSet::Input,      // 1. Handle input first
    GameSystemSet::UI,         // 2. Update UI second  
    GameSystemSet::Gameplay,   // 3. Run game logic last
).chain())
```

## 🔄 Critical System Dependencies

### Combat Pipeline (main.rs:132-136)
1. **tower_targeting_system** → Find enemies in range
2. **projectile_spawning_system** → Create projectiles  
3. **projectile_movement_system** → Move toward targets
4. **collision_system** → Handle impact and damage

**Why Order Matters**: Each system depends on the previous system's state changes.

### Enemy Management Pipeline
1. **path_generation_system** → Create dynamic paths (BEFORE spawning)
2. **enemy_spawning_system** → Create enemy entities
3. **enemy_movement_system** → Update positions along path  
4. **enemy_cleanup_system** → Remove dead/completed enemies

## 🎯 Component Composition Strategy

### Enemy Entity
```
Enemy = Entity + Enemy + Health + PathProgress + Transform + Sprite
```

### Tower Entity  
```
Tower = Entity + Tower + Transform + Sprite + (SelectionIndicator)
```

## 🔧 Resource Management

### Global State Resources
- **Economy**: Money/resource tracking
- **WaveManager**: Wave progression and timing
- **GameState**: Overall game flow control
- **EnemyPath**: Shared pathfinding data

### UI State Resources
- **MouseInputState**: Input handling
- **TowerSelectionState**: Selected tower tracking  
- **DebugVisualizationState**: Debug rendering toggles

## 💡 Best Practices Demonstrated

1. **Single Responsibility**: Each component has one clear purpose
2. **System Parameters**: Proper query patterns with `&` and `&mut`
3. **Marker Components**: Tags like `PathVisualization` for entity categorization
4. **Resource Sharing**: Global state accessible across systems

This architecture provides excellent separation of concerns and makes the codebase highly maintainable and testable.

---
*Part of Tower Defense Wiki*