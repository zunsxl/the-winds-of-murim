#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MurimResidentTypes.h"
#include "MurimResidentActor.generated.h"

class UAnimSequence;
class UCapsuleComponent;
class UMurimResidentAnimInstance;
class USkeletalMesh;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class UMurimTimeWeatherSubsystem;
struct FMurimResidentLook;

/** One resident of Shuangjin. The actor's place is the ground between the feet, +X is ahead. */
UCLASS(NotBlueprintable, Transient)
class MURIMGAME_API AMurimResidentActor : public AActor
{
	GENERATED_BODY()

public:
	AMurimResidentActor();

	/** Gives the actor its person. Call it once, right after spawning. */
	void Become(const FMurimResidentSpec& InResident, USkeletalMesh* Shape, UAnimSequence* Stance,
	            UAnimSequence* Walk = nullptr);

	const FMurimResidentSpec& GetResident() const
	{
		return Resident;
	}
	/** Changes the appearance only. A look for another model leaves this actor untouched. */
	bool ApplyLook(const FMurimResidentLook& Look);
	int32 GetLookId() const
	{
		return LookId;
	}
	USkeletalMeshComponent* GetMesh() const
	{
		return Mesh;
	}
	UCapsuleComponent* GetBody() const
	{
		return Body;
	}
	UMurimResidentAnimInstance* GetAnim() const;
	/** The point between the eyes in the world, as last posed. */
	FVector GetEyesCm() const;

	/** Whether this body stops the hero and the free camera. */
	void SetSolid(bool bSolid);
	/** Ground covered by two steps. Zero if the resident has no usable walk. */
	double GetWalkCycleCm() const;
	/** After moving, give the pose the actual horizontal speed. Use zero on stopping or turning in place. */
	void SetWalkingSpeed(double SpeedCmPerSec);
	/** The six workroom contacts fit only the stance. Restore them after both feet have settled. */
	void SetSoleContact(UStaticMeshComponent& Contact);
	void RefreshSoleContact();
	/** Holds steps, breath, lids and eyes while a menu is open. */
	void SetHeld(bool bHeld);
	/** Works out how much rain reaches this place: 0 under a roof, 1 in the open. The materials read it. */
	void ReadShelter(const UMurimTimeWeatherSubsystem* Weather);
	/** -1 before the shelter has been read. */
	float GetExposure() const
	{
		return Exposure;
	}

private:
	bool IsCovered(const FVector& HeadCm, const UMurimTimeWeatherSubsystem* Weather) const;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Resident")
	TObjectPtr<USceneComponent> Ground = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Resident")
	TObjectPtr<UCapsuleComponent> Body = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Resident")
	TObjectPtr<USkeletalMeshComponent> Mesh = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> SoleContact = nullptr;

	FMurimResidentSpec Resident;
	int32 LookId = 0;
	float Exposure = -1.0f;
};
