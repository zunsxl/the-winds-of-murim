#pragma once

#include "CollisionQueryParams.h"
#include "Math/Vector.h"

class AActor;
class UWorld;

/** Measured in world centimetres at the feet. Both the editor survey and live walks use these floor rules. */
struct MURIMGAME_API FMurimFooting
{
	static constexpr float RadiusCm = 30.0f;
	static constexpr float HalfHeightCm = 86.0f;
	static constexpr double StepCm = 19.0; // 18 cm riser and 1 cm of surface wear

	/** The editor fits guarded links through the openings. In play the real leaves always count. */
	explicit FMurimFooting(const UWorld& InWorld, const AActor* Walker = nullptr, bool bSurvey = false);
	bool FloorAt(const FVector& At, double& FloorCm) const;
	bool CanStand(const FVector& Feet, float MarginCm = 0.0f) const;
	/** Check the full body between two supported positions, including moving obstacles. */
	bool Clear(const FVector& From, const FVector& To) const;
	/** Sample at equal distances, independent of frame time. A failed run leaves no partial walk. */
	bool Measure(const FVector& From, const FVector& To, TArray<FVector>* Out = nullptr) const;

private:
	bool Contact(const FVector& At, double& Height) const;
	const UWorld& World;
	FCollisionQueryParams Query;
	FCollisionResponseParams Response;
};
