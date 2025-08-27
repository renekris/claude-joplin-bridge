# ⚙️ Systems Analysis

## System Execution Order (main.rs:85-89)

The game uses a sophisticated three-phase execution pipeline:

### Phase 1: Input Processing (GameSystemSet::Input)
```rust
mouse_input_system  // Handles all user interactions
```
- **Runs in**: All app states (Playing, Paused)
- **Updates**: MouseInputState resource
- **Connects to**: Tower placement, UI interactions

### Phase 2: UI Management (GameSystemSet::UI)  
Complex chain of 15+ UI systems:
```rust
// Interaction systems (consume UI clicks)
tower_type_button_system,
upgrade_button_system,
tower_selection_system,
// ... plus update systems for displays
```

### Phase 3: Gameplay Logic (GameSystemSet::Gameplay)
**Only runs in AppState::Playing state**

## Critical Combat Systems Chain

### 1. Tower Targeting System
**Query**: `Query<(&Tower, &Transform)>`
**Logic**:
- Find all enemies within tower range
- Select closest enemy to path end  
- Update tower's target reference

**Why First**: Must establish targets before projectile creation

### 2. Projectile Spawning System
**Query**: `Query<&Tower>` with valid targets
**Dependencies**: Must run AFTER targeting
**Logic**: 
- Create projectile entities for towers with targets
- Apply fire rate cooldown limiting
- Set initial projectile position and velocity

### 3. Projectile Movement System  
**Query**: `Query<(&mut Transform, &Projectile)>`
**Logic**:
- Update projectile positions toward targets
- Handle projectile lifetime and bounds
- Remove projectiles that miss or expire

### 4. Collision System
**Query**: Multiple queries for projectiles and enemies
**Dependencies**: Must run AFTER movement
**Logic**:
- Distance-based collision detection  
- Apply projectile damage to enemy health
- Remove both projectile and enemy if needed

## Enemy Management Systems

### Path Generation System (CRITICAL FIRST)
**Resource**: `ResMut<EnemyPath>`
**Timing**: Runs BEFORE enemy spawning
**Logic**:
- Generate dynamic paths based on current wave
- Update path visualization entities
- Cache pathfinding data for performance

### Enemy Spawning System
**Dependencies**: Requires valid EnemyPath
**Logic**:
- Create Enemy + Health + PathProgress entities
- Apply wave-based stat scaling
- Position enemies at path start

### Enemy Movement System  
**Query**: `Query<(&mut Transform, &Enemy, &mut PathProgress)>`
**Logic**:
- Calculate position along path using PathProgress
- Update Transform to new position
- Handle smooth movement interpolation

### Enemy Cleanup System
**Query**: `Query<(Entity, &Health, &PathProgress)>`
**Logic**:
- Remove enemies with health ≤ 0
- Remove enemies that completed path
- Award money for killed enemies

## Race Condition Prevention

### Why Order Matters
```rust
.chain()  // Ensures sequential execution
```

**Without proper ordering**:
- Projectiles could spawn without targets
- Collision detection on unmoved projectiles
- Health updates before damage application
- Path following before path generation

### System Dependencies Visualization
```
Tower Targeting → Valid Targets Available
     ↓
Projectile Spawning → Projectiles Created  
     ↓
Projectile Movement → Updated Positions
     ↓  
Collision Detection → Damage Applied
     ↓
Health Updates → Entity Cleanup
```

## Debug and Visualization Systems

### Debug Toggle System (F1 key)
- Toggles DebugVisualizationState resource
- Enables/disables range indicators
- Shows path visualization

### Debug UI System (F2 key)  
- Complex interactive cheat panel
- Performance monitoring display
- Real-time game state manipulation

### Grid Systems (F3/F4 keys)
- UnifiedGridSystem management
- Grid visualization toggle
- Auto grid mode switching

## Performance Considerations

### Query Optimization
- Specific component combinations reduce iteration
- Optional components with `Option<&Component>`
- Marker components for efficient filtering

### System Scheduling
- Parallel execution where possible
- `.chain()` only when dependencies exist
- State filtering reduces unnecessary work

### Resource Access Patterns
- `Res<T>` for read-only access
- `ResMut<T>` for mutable access  
- Proper borrowing prevents conflicts

## Testing Integration

### System Tests
- **integration_tests.rs**: Multi-system interactions
- **integration_pipeline_test.rs**: Complete game flow
- **path_generation_tests.rs**: Path system validation

### Component-System Integration
- Systems tested with mock component data
- Component behavior verified through system interactions
- Performance benchmarks for critical paths

The system architecture demonstrates excellent dependency management and provides a robust foundation for complex game mechanics.

---
*Part of Tower Defense Wiki*