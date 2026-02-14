#!/bin/bash

# 1. Initialize Conda for Shell Script
# This line ensures 'conda activate' works inside a script
eval "$(conda shell.bash hook)"

echo "🚀 Activating Conda Environment: superset_env..."
conda activate superset_env

# 2. Set Superset Variables
export FLASK_APP=superset

# 3. Launch Superset in Background
echo "⚡ Starting Superset Server on Port 8088..."
superset run -p 8088 --with-threads --reload --debugger &

# Capture the Process ID
SERVER_PID=$!

# 4. Wait & Open Browser
echo "⏳ Waiting 5 seconds for initialization..."
sleep 5

echo "🌍 Opening Dashboard..."
xdg-open http://localhost:8088/

# 5. Keep the script running
wait $SERVER_PID
