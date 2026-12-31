/// @file shape.hpp
/// @brief Shapes.
#pragma once

/// Geometry types.
namespace geo {

/// A shape with an area.
class Shape {
public:
    virtual ~Shape() = default;
    /// Compute the area.
    /// @return The area in square units.
    virtual double area() const = 0;
};

/// A circle.
class Circle : public Shape {
public:
    /// Create a circle.
    /// @param radius The radius.
    explicit Circle(double radius) : radius_(radius) {}
    double area() const override;

private:
    double radius_;
};

} // namespace geo
