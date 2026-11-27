from pathlib import Path
from setuptools import find_packages, setup

README = (Path(__file__).parent / "README.md").read_text(encoding="utf-8")

setup(
    name="tetris",
    version="0.1.0",
    description="Tetris game using Pygame",
    long_description=README,
    long_description_content_type="text/markdown",
    packages=find_packages(include=["tetris", "tetris.*"]),
    package_data={"tetris": ["screen.json", "scores.txt"]},
    include_package_data=True,
    python_requires=">=3.8",
    install_requires=["pygame"],
    entry_points={
        "console_scripts": [
            "tetris=tetris.main:run_game",
        ],
    },
)
