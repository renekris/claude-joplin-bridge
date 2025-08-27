# 🏠 Tower Defense Wiki - Complete Reference

Welcome to the comprehensive documentation for the Rust + Bevy tower defense project! This wiki provides complete technical breakdown with interconnected navigation.

**⚡ SYNC TEST UPDATE**: This line was added to test incremental sync functionality!

## 🎯 Project Overview

**Current State**: Phase 1+ Complete - Full Combat System Operational
- ✅ Enemy spawning with wave progression  
- ✅ Tower placement and targeting
- ✅ Projectile systems with collision
- ✅ Complete combat loop with health/damage
- ✅ Economic system and UI management
- ✅ Debug tools and visualization

**Tech Stack**: Bevy 0.16 + Rust 1.89.0 + ECS Architecture
**Test Coverage**: 20+ comprehensive test files with TDD approach

## 📋 Quick Navigation

### 🏗️ Architecture
- **ECS Pattern**: Entity-Component-System with clean separation
- **Components**: Pure data (Enemy, Tower, Health, PathProgress)  
- **Systems**: Game logic with critical ordering dependencies
- **Resources**: Global state management (Economy, WaveManager)
- **Plugins**: Modular architecture (Debug, Rendering, Pause)

### 🎮 Game Mechanics
- **Wave Progression**: Manual triggering with dynamic paths
- **Combat Flow**: Tower → Target → Projectile → Damage → Cleanup
- **Economy**: Money from enemy elimination
- **Controls**: SPACE (wave), ESC (pause), F1-F4 (debug)

### 🧪 Testing Framework
- **20+ Test Files**: Component, integration, performance tests
- **TDD Approach**: Tests written before implementation
- **Current Status**: 1 failing economy test needs attention

## 🔗 Related Wiki Notes

*See other notes in this wiki for detailed breakdowns of each component and system.*

## 📊 Project Metrics
- **Language**: Rust 1.89.0 with Bevy 0.16
- **Architecture**: Clean ECS with system ordering
- **Files**: 30+ source modules, 20+ test files  
- **Features**: Complete tower defense with debug tools

---
*Last Updated: $(date) - Comprehensive technical documentation*