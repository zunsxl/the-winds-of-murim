#pragma once

#include "Core/MurimGameTypes.h"
#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "MurimHeroTypes.h"
#include "MurimHeroCharacter.generated.h"

class AMurimDoorActor;
struct FMurimDoorBody;
struct FMurimShuangjinBoundsConfig;
class UMurimDoorRegistrySubsystem;
class UMurimHeroAnimInstance;
class UMurimHeroCameraComponent;
class UMurimHeroMovementComponent;

/** The playable hero, Hua Yan, on foot (v0.3.0). The controller feeds intent, the movement component moves the body. */
UCLASS()
class MURIMGAME_API AMurimHeroCharacter : public ACharacter
{
	GENERATED_BODY()

public:
	explicit AMurimHeroCharacter(const FObjectInitializer& ObjectInitializer);

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual float TakeDamage(float DamageAmount, const FDamageEvent& DamageEvent, AController* EventInstigator,
	                         AActor* DamageCauser) override;

	/** Session health is independent of cultivation, including Blood Essence and its injury cap. */
	static constexpr float MaxHealth = 100.0f;
	float GetHealth() const { return Health; }
	void SetHealth(float Value);
	/** Below the world there is always a way back. The engine would destroy the hero here. */
	virtual void FellOutOfWorld(const UDamageType& DamageType) override;

	/** Stands the hero here with the camera behind. Finds the floor within a step of the given height. */
	void PlaceAt(const FVector& FeetCm, double YawDeg);
	void SetIntent(const FMurimHeroIntent& Intent);
	/** Freezes body, animation and camera while a menu is open. The city keeps its own clock. */
	void SetSimulationPaused(bool bPaused);

	/** Opens or closes the door in front of the hero. False when there is none. */
	bool InteractWithDoor();
	const FMurimDoorTargetInfo& GetDoorTargetInfo() const
	{
		return DoorTarget;
	}
	AMurimDoorActor* GetTargetDoorActor() const
	{
		return DoorActor.Get();
	}

	FVector GetFeetCm() const;
	const FMurimHeroMotion& GetMotion() const;
	/** The last place the hero stood safely. Water returns the hero here. */
	const FVector& GetLastSafeFeetCm() const
	{
		return LastSafeFeetCm;
	}

	UMurimHeroCameraComponent* GetHeroCamera() const
	{
		return HeroCamera;
	}
	UMurimHeroMovementComponent* GetHeroMovement() const
	{
		return HeroMovement;
	}
	UMurimHeroAnimInstance* GetHeroAnim() const;

	/** What the doors wait for and let through. Pass it to UMurimDoorRegistrySubsystem::StepAllDoors every frame. */
	FMurimDoorBody GetDoorBody() const;
	/** Water level and the edges of the playable ground. BeginPlay reads them from ShuangjinBounds.json. */
	void SetSurroundings(const FMurimShuangjinBoundsConfig& Bounds);
	/** How often water, the map edge or a hole has sent the hero back to safe ground, for telemetry. */
	int32 GetRescueCount() const
	{
		return RescueCount;
	}
	/** Lists the hero mesh and animation clip asset paths for background async preloading while on the title screen. */
	static void CollectPreloadAssetPaths(TArray<FSoftObjectPath>& OutPaths);

private:
	float Health = MaxHealth;
	void LoadBody();
	bool FindFloor(const FVector& NearFeetCm, FVector& OutFeetCm) const;
	/** Tells the renderer that the view jumps, so that nothing smears from the old place to the new one. */
	void CutView() const;
	bool IsLost() const;
	void ReturnToSafeGround();
	void RememberSafeGround(double DeltaSeconds);
	bool IsFirmHere() const;
	void ShowBodyOnSteps();

	bool ShouldRefreshDoorTarget(double ReachCm, bool bMoving) const;
	void SyncDoorProximityCache(const UMurimDoorRegistrySubsystem& Registry);
	bool ScanCachedDoors(const FVector& FeetCm, double ProximitySqCm, double& OutMinDistSq, bool& bOutHadStale) const;
	bool HasDoorWithinReach(const FVector& FeetCm, double ReachCm, bool bForce);
	void RefreshDoorTarget(bool bForce = false);
	AMurimDoorActor* TraceDoor(const FVector2D& Direction, double ReachCm, double RadiusCm) const;
	void ShowDoorTarget(AMurimDoorActor* Door);

	UPROPERTY(VisibleAnywhere, Category = "Murim|Hero")
	TObjectPtr<UMurimHeroMovementComponent> HeroMovement = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Hero")
	TObjectPtr<UMurimHeroCameraComponent> HeroCamera = nullptr;

	FMurimDoorTargetInfo DoorTarget;
	TWeakObjectPtr<AMurimDoorActor> DoorActor;
	FVector LastDoorCheckFeetCm = FVector::ZeroVector;
	double LastDoorCheckCameraYawDeg = 0.0;
	double LastDoorCheckFacingYawDeg = 0.0;
	double LastDoorCheckReachCm = 0.0;
	bool bLastDoorCheckMoving = false;
	bool bDoorTargetCacheValid = false;
	TArray<TWeakObjectPtr<AMurimDoorActor>> CachedDoors;
	int32 CachedDoorRegistryCount = -1;
	FVector DoorFreeAnchorCm = FVector::ZeroVector;
	double DoorFreeMinDistCm = 0.0;
	bool bDoorFreeBubbleValid = false;
	FVector LastSafeFeetCm = FVector::ZeroVector;
	double LastSafeYawDeg = 0.0;
	FVector LastSafeCheckFeetCm = FVector::ZeroVector;
	double LastSafeCheckYawDeg = 0.0;
	bool bSafeCheckCacheValid = false;
	double SafeCheckSec = 0.0;
	bool bHasSafeGround = false;
	double WaterZCm = -1.0e9;
	FBox2D PlayableBounds = FBox2D(ForceInit);
	int32 RescueCount = 0;
	bool bSimulationPaused = false;
};
