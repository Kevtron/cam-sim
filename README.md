# Cam Simulator

A Python GUI application for simulating radial cams. Define follower displacement paths (sinusoid, cardioid, cycloidal, polynomial, or custom expression), choose knife-edge or roller followers, visualize the cam profile with live updates, animate rotation, and export to CSV or DXF for CAD.

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```bash
python main.py
```

## Features

- **Path types**: Sinusoid, Cardioid, Cycloidal, Polynomial, Custom expression
- **Follower types**: Knife-edge (point) or roller
- **Live preview**: Cam profile updates as parameters change
- **Animation**: Rotating cam with follower position
- **Export**: CSV (x,y) or DXF for CAD/CNC
