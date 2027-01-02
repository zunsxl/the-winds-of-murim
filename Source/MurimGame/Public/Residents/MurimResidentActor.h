#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MurimResidentMoveModel.h"
#include "MurimResidentTypes.h"
#include "MurimResidentActor.generated.h"

class UAnimSequence;
class UCapsuleComponent;
class UMurimResidentAnimInstance;
class USkeletalMesh;
class USkeletalMeshComponent;
class UStaticMesh;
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

	/** Gives the actor its person and, for an additional resident, their permanent look before the first pose. */
	void Become(const FMurimResidentSpec& InResident, USkeletalMesh* Shape, UAnimSequence* Stance,
	            UAnimSequence* Walk = nullptr, const FMurimResidentLook* PermanentLook = nullptr);

	/** The model (1 to 24) with this actor's own starting position and heading. */
	const FMurimResidentSpec& GetResident() const
	{
		return Resident;
	}
	/** The person in Population, independent of the model and any preview on the original cast. */
	int32 GetPopulationId() const
	{
		return PopulationId;
	}
	/** Only the original cast accepts previews, each on its own model. */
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
	/** A lower body for somebody who sits or lies, and the full one again with 0. */
	void SetBodyHeight(double Cm);

	/** The top of a seat or bed that cloth rests on: middle in the world, half sizes along and across YawDeg. */
	void SetSeatTop(const FVector& MiddleCm, const FVector2D& HalfCm, double YawDeg);
	/** Close enough to take up what was set down without a step. */
	bool AreThingsNear() const;
	/** Whether load and tools have to be on the body for the present gait and are not meant to stay behind. */
	bool WantsThings() const;
	const FVector& GetThingsPlaceCm() const
	{
		return ThingsStandCm;
	}
	double GetThingsYawDeg() const
	{
		return ThingsYawDeg;
	}

	/** The moves of the file with their clips. What is missing is left out and logged once. */
	void LearnMoves(const FMurimResidentMoves& InMoves);
	/** Loads load, tools and shared things once, before they are first needed. */
	void PrepareThings();
	/** From this joint back to where things of their own were cut from the whole person. */
	FTransform UnbindOf(FName Joint) const;
	const FMurimResidentMoves& GetMoveFacts() const
	{
		return Facts;
	}
	/** The hand for doors. The other one keeps what it holds. */
	bool OpensWithLeft() const
	{
		return !Facts.bRightHand;
	}
	const FMurimResidentMoveModel& GetMoves() const
	{
		return Moves;
	}
	bool CanDo(EMurimResidentMove Move) const;
	/** Also everything that has to come before it, see FMurimResidentMoveModel::Ask. */
	bool CanAsk(EMurimResidentMove Move) const;
	/** Through whatever the present posture needs first. False when the person has no such clip. */
	bool Do(EMurimResidentMove Move, bool bLeaveThings = false);
	bool Stumble(EMurimResidentMove Way);
	/** The present clip goes on from this moment. */
	void SkipTo(double Seconds);
	/** Ends work or a meal without getting up. */
	void Rest();
	/** The time that clips and postures go by. Frame by frame while no menu is open. */
	void StepMoves(double DeltaSeconds);
	bool IsHeld() const;
	/** Keep hands and any gear attached to them current even on the first frame back in view. */
	void SetContinuousPose(bool bContinuous);
	/** Back to the stance at once with everything on the body. */
	void ResetMoves();
	/** Where the body stops, or below 0, and how much of a turn is left. The feet land accordingly. */
	void SetWayAhead(double StopInCm, double YawLeftDeg);

	/** How they walk from now on. Somebody without that clip takes the delivered walk. */
	void SetGait(EMurimResidentMove Gait);
	/** The gait that will really be played. */
	EMurimResidentMove GetGait() const;
	/** As fast as this gait goes with this person's stride. */
	double GetPaceCmPerSec(bool bSnow) const;
	bool HasOwnLoad() const;
	/** Whether load and tools on the ground stay behind when this person walks off. */
	void SetLeavesThings(bool bLeaves)
	{
		bLeavesThings = bLeaves;
	}
	/** Gets up, sets down and takes up whatever stands against walking. True once the feet are free. */
	bool GetReadyToWalk();
	/** 0 to 1: how much the surfaces of the body, and of what it holds, keep clothes from coming through each other. */
	void ShowSurfaceHelp(float Share01);
	/** Shows or clears the thing that a clip carries apart from the body. */
	UStaticMeshComponent* GetThing(EMurimResidentThing Thing) const;
	/** A tool or dish at a permanent station. It stays there when no clip holds it. */
	void KeepThingAt(EMurimResidentThing Thing, const FTransform& Place);

	/** Ground covered by two steps. Zero if the resident has no usable walk. */
	double GetWalkCycleCm() const;
	/** After moving, give the pose the actual horizontal speed. Use zero on stopping or turning in place. */
	void SetWalkingSpeed(double SpeedCmPerSec, double StrideShare = 1.0);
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
	bool SetAppearance(const FMurimResidentLook& Look);
	bool IsCovered(const FVector& HeadCm, const UMurimTimeWeatherSubsystem* Weather) const;
	void SyncMove();
	bool CarriesOnTheWayTo(EMurimResidentMove Move, bool bLeaveThings) const;
	void WarnOfMissing(const TArray<FString>& Missing) const;
	FMurimResidentMoveLengths ReadLengths() const;
	void ShowThings(const FMurimResidentClipSpec* Clip);
	bool AreThingsApart(const FMurimResidentClipSpec* Clip) const;
	bool AreHandsOnTheWay() const;
	bool IsInHand(EMurimResidentThing Thing) const;
	void LetGo(EMurimResidentThing Thing);
	void SpreadGround(EMurimResidentMove Clip);
	EMurimResidentThings WhatOfThings(EMurimResidentMove Goal, bool bLeaveThings = false) const;
	UStaticMeshComponent* FetchThing(EMurimResidentThing Thing);
	void HoldThing(EMurimResidentThing Thing, EMurimResidentCarrier Carrier);

	UPROPERTY(VisibleAnywhere, Category = "Murim|Resident")
	TObjectPtr<USceneComponent> Ground = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Resident")
	TObjectPtr<UCapsuleComponent> Body = nullptr;

	UPROPERTY(VisibleAnywhere, Category = "Murim|Resident")
	TObjectPtr<USkeletalMeshComponent> Mesh = nullptr;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> SoleContact = nullptr;

	/** By thing. Made when a clip first needs them. */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> Things;
	TMap<EMurimResidentThing, FTransform> Stations;

	FMurimResidentSpec Resident;
	int32 PopulationId = 0;
	int32 LookId = 0;
	FMurimResidentMoves Facts;
	FMurimResidentMoveModel Moves;
	EMurimResidentMove WantedGait = EMurimResidentMove::Walk;
	int32 PlayedSerial = 0;
	uint32 MissingThings = 0;
	float SurfaceHelp01 = 0.0f;
	bool bThingsApart = false;
	bool bHandsOnTheWay = false;
	bool bLeavesThings = false;
	bool bOnGround = false;                      // The surfaces lay hanging cloth on it
	FVector ThingsStandCm = FVector::ZeroVector; // Where the person stood when setting them down
	double ThingsYawDeg = 0.0;
	bool bThingsReady = false;
	float Exposure = -1.0f;
};
