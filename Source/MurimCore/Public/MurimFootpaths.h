#pragma once

#include "Containers/Array.h"
#include "Containers/Map.h"
#include "Containers/Set.h"
#include "Containers/UnrealString.h"
#include "Math/Vector.h"

/** A walkable segment in either direction. A cart crossing runs from one pavement to the other. */
struct MURIMCORE_API FMurimFootpathLink
{
	int32 A = INDEX_NONE;
	int32 B = INDEX_NONE;
	FString DoorId;
	bool bCartCrossing = false;

	/** The opposite end, or INDEX_NONE if Point is not an end. */
	int32 Other(int32 Point) const;
};

/** Oriented clearance for a visible prop without pawn collision. Extent already includes the walking body. */
struct MURIMCORE_API FMurimFootpathObstacle
{
	FVector Centre;
	FVector Extent;
	double YawDeg;

	bool Intersects(const FVector& From, const FVector& To) const;
};

/** One connected network in world centimetres. Point and link indices follow the source order. */
class MURIMCORE_API FMurimFootpaths
{
public:
	static constexpr int32 MaxPoints = 200000;
	static constexpr int32 MaxLinks = 500000;
	static constexpr int32 MaxPlaces = 50000;
	static constexpr int32 MaxObstacles = 32768;

	/** Replaces the network. Invalid data leaves it empty. Several place IDs may share a point. */
	bool Build(TArray<FVector> InPoints, TArray<FMurimFootpathLink> InLinks, TMap<FString, int32> InPlaces,
	           TArray<FVector> InCartWay = {}, TArray<FMurimFootpathObstacle> InObstacles = {});
	const TArray<FVector>& GetPoints() const;
	const TArray<FMurimFootpathLink>& GetLinks() const;
	const TMap<FString, int32>& GetPlaces() const;
	const TArray<int32>& LinksAt(int32 Point) const;

	/** All point indices within RadiusCm, sorted by 3D distance and then by index. */
	void Nearby(const FVector& Feet, double RadiusCm, TArray<int32>& OutPoints) const;
	/** Check the measured floor profile against visible props, including a step partway across a cart lane. */
	bool ClearsDressing(const FVector& From, const FVector& To) const;
	/** Applies to arbitrary joins as well as exported links. Only a marked crossing may enter the tracks. */
	bool AllowsWalk(const FVector& From, const FVector& To, bool bCartCrossing = false) const;

	/** Shortest walk in 3D, as link indices in travel order. A walk to the same point succeeds with no links. */
	bool FindPath(int32 From, int32 To, TArray<int32>& OutLinks, const TSet<int32>& BlockedLinks = {}) const;

private:
	bool IndexPoints();
	bool IndexObstacles();
	bool IndexLinks();
	bool IsConnected() const;

	TArray<FVector> Points;
	TArray<FVector> CartWay;
	TArray<FMurimFootpathObstacle> Obstacles;
	double ObstacleReachCm = 0.0;
	TArray<FMurimFootpathLink> Links;
	TMap<FString, int32> Places;
	TArray<TArray<int32>> Adjacent;
	TArray<int32> ByX;
};
