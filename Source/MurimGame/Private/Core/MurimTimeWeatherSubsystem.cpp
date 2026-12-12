#include "Core/MurimTimeWeatherSubsystem.h"
#include "Camera/MurimCameraRig.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/LightComponent.h"
#include "Components/LocalFogVolumeComponent.h"
#include "Components/SkyLightComponent.h"
#include "Core/MurimConfigFileLoader.h"
#include "Core/MurimConstants.h"
#include "Core/MurimGameMode.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/SkyLight.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Misc/CoreDelegates.h"
#include "Misc/PackageName.h"
#include "NiagaraComponent.h"

namespace
{
struct FTimePhaseWeights
{
	float SunUp = 0.0f;
	float Day = 0.0f;
	float Twilight = 0.0f;
	float Dawn = 0.0f;
	float Dusk = 0.0f;
	float Night = 0.0f;
};

struct FFogTargetParams
{
	float Density = 0.0035f;
	float StartDistance = 14000.0f;
	float MaxOpacity = 0.45f;
	FLinearColor Color = FLinearColor(0.68f, 0.77f, 0.88f, 1.0f);
};

FLinearColor ToLinearColor(const FMurimVec3& V)
{
	return FLinearColor(static_cast<float>(V.X), static_cast<float>(V.Y), static_cast<float>(V.Z), 0.0f);
}

FVector ToSafeNormalVector(const FMurimVec3& V)
{
	return FVector(V.X, V.Y, V.Z).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
}

float ComputeMistOnlyRate(const FMurimMpcParameterSnapshot& Mpc)
{
	if (Mpc.RainIntensity >= 0.15f || Mpc.SnowIntensity >= 0.15f)
	{
		return 0.0f;
	}
	return FMath::Clamp((Mpc.MistDensity - 0.10f) / 0.75f, 0.0f, 1.0f);
}

float ComputeCombinedValleyMistRate(const FMurimMpcParameterSnapshot& Mpc)
{
	return FMath::Max(ComputeMistOnlyRate(Mpc), 0.45f * FMath::Clamp(Mpc.MorningMistWeight, 0.0f, 1.0f));
}

void SetMpcScalarIfChanged(UMaterialParameterCollectionInstance* Mpc, const FName& ParamName, float NewVal,
                           float& CachedVal, bool bForce)
{
	if (bForce || NewVal != CachedVal)
	{
		Mpc->SetScalarParameterValue(ParamName, NewVal);
		CachedVal = NewVal;
	}
}

void SetMpcVectorIfChanged(UMaterialParameterCollectionInstance* Mpc, const FName& ParamName,
                           const FLinearColor& NewVal, FLinearColor& CachedVal, bool bForce)
{
	if (bForce || NewVal != CachedVal)
	{
		Mpc->SetVectorParameterValue(ParamName, NewVal);
		CachedVal = NewVal;
	}
}

FTimePhaseWeights ComputeTimePhaseWeights(float Time01)
{
	FTimePhaseWeights W;
	// Align strictly with ClockConfig boundaries: Dawn [500,700), Day [700,1800), Dusk [1800,2000), Night [2000,2400) U
	// [0,500).
	const float DawnRise = FMath::SmoothStep(0.2083333f, 0.2583333f, Time01);
	const float DuskFall = 1.0f - FMath::SmoothStep(0.7833333f, 0.8333333f, Time01);
	W.SunUp = DawnRise * DuskFall;
	W.Night = 1.0f - W.SunUp;

	const float MorningToDay = FMath::SmoothStep(0.28f, 0.34f, Time01);
	const float DayToEvening = 1.0f - FMath::SmoothStep(0.68f, 0.75f, Time01);
	W.Day = MorningToDay * DayToEvening;
	W.Twilight = FMath::Max(0.0f, W.SunUp - W.Day);
	W.Dawn = (Time01 < 0.5f) ? W.Twilight : 0.0f;
	W.Dusk = (Time01 >= 0.5f) ? W.Twilight : 0.0f;
	return W;
}

struct FWeatherBlendWeights
{
	float OvercastAlpha = 0.0f;
	float EffectiveLightAlpha = 0.0f;
	float PlainOvercastBlend = 1.0f;
	float RainBlend = 0.0f;
	float SnowBlend = 0.0f;
};

FWeatherBlendWeights ComputeWeatherBlendWeights(const FMurimMpcParameterSnapshot& Mpc)
{
	FWeatherBlendWeights Out;
	Out.OvercastAlpha = FMath::Clamp((Mpc.CloudCoverage - 0.15f) / 0.85f, 0.0f, 1.0f);
	const float RainW = FMath::Clamp(Mpc.RainIntensity, 0.0f, 1.0f);
	const float SnowW = FMath::Clamp(Mpc.SnowIntensity, 0.0f, 1.0f);
	const float PrecipSum = RainW + SnowW;
	Out.RainBlend = (PrecipSum > 1.0f) ? (RainW / PrecipSum) : RainW;
	Out.SnowBlend = (PrecipSum > 1.0f) ? (SnowW / PrecipSum) : SnowW;
	Out.PlainOvercastBlend = FMath::Max(0.0f, 1.0f - Out.RainBlend - Out.SnowBlend);
	Out.EffectiveLightAlpha = FMath::Max(Out.OvercastAlpha, FMath::Clamp(PrecipSum, 0.0f, 1.0f));
	return Out;
}

struct FDirLightDriveParams
{
	float MinUpZ = -1.0f;
	float MaxUpZ = 1.0f;
	float Intensity = 0.0f;
	FLinearColor Color = FLinearColor::White;
	bool bAllowAtmosphereSunLight = false;
	bool bEnableLightShaftOcclusion = false;
	bool bEnableLightShaftBloom = false;
	float BloomScale = 0.0f;
	float BloomMaxBrightness = 1.85f;
	float BloomThreshold = 0.45f;
	FColor BloomTint = FColor(255, 228, 185, 255);
	float OcclusionMaskDarkness = 0.55f;
	float VolumetricScatteringIntensity = 1.55f;
	float SpecularScale = 1.0f;
	float LightSourceAngle = -1.0f;
	bool bCastCloudShadows = false;
	float CloudShadowStrength = 0.42f;
	float CloudShadowExtent = 45.0f;
};

void ClampDirectionZ(FVector& SourceDir, float TargetZ)
{
	const double ClampedZ = FMath::Clamp(static_cast<double>(TargetZ), -0.99, 0.99);
	const double HorizLen = FMath::Sqrt(SourceDir.X * SourceDir.X + SourceDir.Y * SourceDir.Y);
	const double TargetHorizLen = FMath::Sqrt(1.0 - ClampedZ * ClampedZ);
	if (HorizLen > UE_SMALL_NUMBER)
	{
		const double Scale = TargetHorizLen / HorizLen;
		SourceDir.X *= Scale;
		SourceDir.Y *= Scale;
	}
	else
	{
		SourceDir.X = TargetHorizLen;
		SourceDir.Y = 0.0;
	}
	SourceDir.Z = ClampedZ;
}

void ApplyDirectionalCloudShadows(UDirectionalLightComponent* DirComp, const FDirLightDriveParams& Params)
{
	bool bCloudDirty = false;
	if (static_cast<bool>(DirComp->bCastCloudShadows) != Params.bCastCloudShadows)
	{
		DirComp->bCastCloudShadows = Params.bCastCloudShadows;
		bCloudDirty = true;
	}
	if (Params.bCastCloudShadows &&
	    !FMath::IsNearlyEqual(DirComp->CloudShadowStrength, Params.CloudShadowStrength, 1e-4f))
	{
		DirComp->CloudShadowStrength = Params.CloudShadowStrength;
		bCloudDirty = true;
	}
	if (Params.bCastCloudShadows &&
	    !FMath::IsNearlyEqual(DirComp->CloudShadowExtent, Params.CloudShadowExtent, 1e-3f))
	{
		DirComp->CloudShadowExtent = Params.CloudShadowExtent;
		bCloudDirty = true;
	}
	if (bCloudDirty)
	{
		DirComp->MarkRenderStateDirty();
	}
}

void ApplyDirectionalLightShafts(UDirectionalLightComponent* DirComp, const FDirLightDriveParams& Params, bool bActive)
{
	const bool bAllowAtmo = bActive && Params.bAllowAtmosphereSunLight;
	if (static_cast<bool>(DirComp->bAtmosphereSunLight) != bAllowAtmo)
	{
		DirComp->SetAtmosphereSunLight(bAllowAtmo);
	}
	if (static_cast<bool>(DirComp->bEnableLightShaftOcclusion) != Params.bEnableLightShaftOcclusion)
	{
		DirComp->SetEnableLightShaftOcclusion(Params.bEnableLightShaftOcclusion);
	}
	if (static_cast<bool>(DirComp->bEnableLightShaftBloom) != Params.bEnableLightShaftBloom)
	{
		DirComp->SetEnableLightShaftBloom(Params.bEnableLightShaftBloom);
	}
	if (!FMath::IsNearlyEqual(DirComp->BloomScale, Params.BloomScale, 1e-4f))
	{
		DirComp->SetBloomScale(Params.BloomScale);
	}
	if (!FMath::IsNearlyEqual(DirComp->BloomMaxBrightness, Params.BloomMaxBrightness, 1e-4f))
	{
		DirComp->SetBloomMaxBrightness(Params.BloomMaxBrightness);
	}
	if (!FMath::IsNearlyEqual(DirComp->OcclusionMaskDarkness, Params.OcclusionMaskDarkness, 1e-4f))
	{
		DirComp->SetOcclusionMaskDarkness(Params.OcclusionMaskDarkness);
	}
	if (!FMath::IsNearlyEqual(DirComp->OcclusionDepthRange, 160000.0f, 1.0f))
	{
		DirComp->SetOcclusionDepthRange(160000.0f);
	}
	if (Params.LightSourceAngle > 0.0f &&
	    !FMath::IsNearlyEqual(DirComp->LightSourceAngle, Params.LightSourceAngle, 1e-4f))
	{
		DirComp->SetLightSourceAngle(Params.LightSourceAngle);
	}
	ApplyDirectionalCloudShadows(DirComp, Params);
}

void ApplyLightShaftAndSpecularSettings(ULightComponent* LightComp, const FDirLightDriveParams& Params, bool bActive)
{
	if (!FMath::IsNearlyEqual(LightComp->SpecularScale, Params.SpecularScale, 1e-4f))
	{
		// UE5.8 SetSpecularScale() clamps to [0, 1]; assign SpecularScale directly so LightSceneProxyDesc receives > 1.0.
		LightComp->SpecularScale = Params.SpecularScale;
		LightComp->MarkRenderStateDirty();
	}
	const float TargetVolScatter = bActive ? Params.VolumetricScatteringIntensity : 0.0f;
	if (!FMath::IsNearlyEqual(LightComp->VolumetricScatteringIntensity, TargetVolScatter, 1e-4f))
	{
		LightComp->SetVolumetricScatteringIntensity(TargetVolScatter);
	}
	if (!FMath::IsNearlyEqual(LightComp->BloomThreshold, Params.BloomThreshold, 1e-4f))
	{
		LightComp->SetBloomThreshold(Params.BloomThreshold);
	}
	if (LightComp->BloomTint != Params.BloomTint)
	{
		LightComp->SetBloomTint(Params.BloomTint);
	}
	if (UDirectionalLightComponent* DirComp = Cast<UDirectionalLightComponent>(LightComp))
	{
		ApplyDirectionalLightShafts(DirComp, Params, bActive);
	}
}

void ApplyDirectionalLight(ADirectionalLight* Light, const FMurimVec3& RawDir, const FDirLightDriveParams& Params)
{
	if (!Light)
	{
		return;
	}
	FVector SourceDir = ToSafeNormalVector(RawDir);
	if (Params.MinUpZ > -0.99f && SourceDir.Z < Params.MinUpZ)
	{
		ClampDirectionZ(SourceDir, Params.MinUpZ);
	}
	if (Params.MaxUpZ < 0.99f && SourceDir.Z > Params.MaxUpZ)
	{
		ClampDirectionZ(SourceDir, Params.MaxUpZ);
	}
	const FRotator TargetRot = (-SourceDir).Rotation();
	if (!Light->GetActorRotation().Equals(TargetRot, 1e-4f))
	{
		Light->SetActorRotation(TargetRot);
	}

	if (ULightComponent* LightComp = Light->GetLightComponent())
	{
		const bool bActive = Params.Intensity > 0.01f;
		const float TargetIntensity = bActive ? Params.Intensity : 0.0f;
		if (!FMath::IsNearlyEqual(LightComp->Intensity, TargetIntensity, 1e-4f))
		{
			LightComp->SetIntensity(TargetIntensity);
		}
		if (LightComp->LightColor != Params.Color.ToFColor(true))
		{
			LightComp->SetLightColor(Params.Color);
		}
		if (LightComp->IsVisible() != bActive)
		{
			LightComp->SetVisibility(bActive);
		}
		if (static_cast<bool>(LightComp->CastShadows) != bActive)
		{
			LightComp->SetCastShadows(bActive);
		}
		ApplyLightShaftAndSpecularSettings(LightComp, Params, bActive);
	}
}

FFogTargetParams ComputeFogParams(const FTimePhaseWeights& W, const FMurimMpcParameterSnapshot& Mpc)
{
	const FLinearColor DayFogCol(0.69f, 0.79f, 0.89f, 1.0f);
	const FLinearColor DawnFogCol(0.86f, 0.72f, 0.62f, 1.0f);
	const FLinearColor DuskFogCol(0.82f, 0.64f, 0.54f, 1.0f);
	const FLinearColor NightFogCol(0.085f, 0.092f, 0.110f, 1.0f);

	FFogTargetParams ClearFog;
	ClearFog.Density = 0.0044f * W.Day + 0.0040f * W.Twilight + 0.0028f * W.Night;
	ClearFog.StartDistance = 10500.0f * W.Day + 13500.0f * W.Twilight + 18000.0f * W.Night;
	ClearFog.MaxOpacity = 0.54f * W.Day + 0.48f * W.Twilight + 0.36f * W.Night;
	ClearFog.Color = DayFogCol * W.Day + DawnFogCol * W.Dawn + DuskFogCol * W.Dusk + NightFogCol * W.Night;

	const float MorningMist = FMath::Clamp(Mpc.MorningMistWeight, 0.0f, 1.0f);
	if (MorningMist > 0.001f)
	{
		ClearFog.Density += 0.0022f * MorningMist;
		ClearFog.StartDistance = FMath::Lerp(ClearFog.StartDistance, 14000.0f, MorningMist);
		ClearFog.MaxOpacity = FMath::Lerp(ClearFog.MaxOpacity, 0.36f, MorningMist);
	}

	const float RainW = FMath::Clamp(Mpc.RainIntensity, 0.0f, 1.0f);
	const float SnowW = FMath::Clamp(Mpc.SnowIntensity, 0.0f, 1.0f);
	const float PrecipW = FMath::Clamp(RainW + SnowW, 0.0f, 1.0f);
	const float MistW = FMath::Clamp((Mpc.MistDensity - 0.10f) / 0.75f, 0.0f, 1.0f) * (1.0f - PrecipW);
	const float WeatherSum = MistW + RainW + SnowW;
	if (WeatherSum <= 0.001f)
	{
		return ClearFog;
	}

	const float MistDensityVal = 0.0068f + 0.0032f * FMath::Clamp(Mpc.MistDensity, 0.0f, 1.0f);
	const float RainDensityVal = 0.009f + 0.008f * RainW;
	const float SnowDensityVal = 0.010f + 0.008f * SnowW;

	const float InvSum = 1.0f / WeatherSum;
	FFogTargetParams WeatherFog;
	WeatherFog.Density = (MistW * MistDensityVal + RainW * RainDensityVal + SnowW * SnowDensityVal) * InvSum;
	WeatherFog.StartDistance = (MistW * 14000.0f + RainW * 18000.0f + SnowW * 18000.0f) * InvSum;
	WeatherFog.MaxOpacity = (MistW * 0.54f + RainW * 0.52f + SnowW * 0.54f) * InvSum;

	const FLinearColor MistCol(0.68f, 0.78f, 0.90f, 1.0f);
	const FLinearColor RainCol(0.62f, 0.70f, 0.80f, 1.0f);
	const FLinearColor SnowCol(0.84f, 0.89f, 0.96f, 1.0f);
	const FLinearColor BaseWeatherCol = (MistCol * MistW + RainCol * RainW + SnowCol * SnowW) * InvSum;
	WeatherFog.Color = FMath::Lerp(BaseWeatherCol, NightFogCol, 0.80f * W.Night);

	const float BlendAlpha = FMath::Clamp(WeatherSum, 0.0f, 1.0f);
	FFogTargetParams Out;
	Out.Density = FMath::Lerp(ClearFog.Density, WeatherFog.Density, BlendAlpha);
	Out.StartDistance = FMath::Lerp(ClearFog.StartDistance, WeatherFog.StartDistance, BlendAlpha);
	Out.MaxOpacity = FMath::Lerp(ClearFog.MaxOpacity, WeatherFog.MaxOpacity, BlendAlpha);
	Out.Color = FMath::Lerp(ClearFog.Color, WeatherFog.Color, BlendAlpha);
	return Out;
}

FDirLightDriveParams BuildSunDriveParams(const FTimePhaseWeights& W, const FWeatherBlendWeights& WB,
                                          float Sunbeam)
{
	const FLinearColor DayColor(1.00f, 0.96f, 0.89f, 1.0f);
	const FLinearColor DawnColor(1.00f, 0.81f, 0.54f, 1.0f);
	const FLinearColor DuskColor(1.00f, 0.74f, 0.46f, 1.0f);
	const FLinearColor ClearSunColor =
	    (W.SunUp > 0.001f) ? (DayColor * W.Day + DawnColor * W.Dawn + DuskColor * W.Dusk) * (1.0f / W.SunUp) : DayColor;
	const float ClearSunIntensity = 9.4f * W.Day + 6.4f * W.Dawn + 6.2f * W.Dusk;
	const FLinearColor OvercastSunColor = FLinearColor(0.82f, 0.89f, 0.98f, 1.0f) * WB.PlainOvercastBlend +
	                                      FLinearColor(0.84f, 0.89f, 0.96f, 1.0f) * WB.RainBlend +
	                                      FLinearColor(0.94f, 0.97f, 1.00f, 1.0f) * WB.SnowBlend;
	const float OvercastSunIntensity =
	    (2.55f * WB.PlainOvercastBlend + 2.90f * WB.RainBlend + 4.2f * WB.SnowBlend) * W.SunUp;

	FDirLightDriveParams SunParams;
	SunParams.Color = FMath::Lerp(ClearSunColor, OvercastSunColor, WB.EffectiveLightAlpha);
	SunParams.Intensity = FMath::Lerp(ClearSunIntensity, OvercastSunIntensity, WB.EffectiveLightAlpha);
	SunParams.bEnableLightShaftOcclusion = true;
	SunParams.bEnableLightShaftBloom = (Sunbeam > 0.05f) && (SunParams.Intensity > 0.01f);
	SunParams.BloomScale = SunParams.bEnableLightShaftBloom ? (0.28f * Sunbeam) : 0.0f;
	SunParams.BloomMaxBrightness = 1.85f;
	SunParams.BloomThreshold = 0.42f;
	SunParams.BloomTint =
	    (FLinearColor(1.00f, 0.86f, 0.64f, 1.0f) * W.Twilight + FLinearColor(1.00f, 0.96f, 0.84f, 1.0f) * (1.0f - W.Twilight))
	        .ToFColor(true);
	SunParams.OcclusionMaskDarkness = FMath::Lerp(0.75f, 0.46f, Sunbeam);
	SunParams.VolumetricScatteringIntensity = 1.55f + 0.95f * W.Twilight;
	SunParams.SpecularScale = 1.0f;
	SunParams.bCastCloudShadows = true;
	SunParams.CloudShadowStrength =
	    (W.SunUp > 0.001f) ? (FMath::Lerp(0.34f, 0.10f, WB.EffectiveLightAlpha) * W.SunUp) : 0.0f;
	SunParams.CloudShadowExtent = 32.0f;
	if (W.SunUp > 0.001f)
	{
		SunParams.MinUpZ = 0.26f * FMath::SmoothStep(0.0f, 0.20f, W.SunUp);
		SunParams.MaxUpZ = 0.81f;
		SunParams.bAllowAtmosphereSunLight = (SunParams.Intensity > 0.01f);
	}
	else
	{
		SunParams.MinUpZ = -1.0f;
		SunParams.MaxUpZ = -0.22f;
		SunParams.Intensity = 0.0f;
		SunParams.bAllowAtmosphereSunLight = false;
	}
	return SunParams;
}

void DriveCelestialLights(ADirectionalLight* SunLight, ADirectionalLight* MoonLight,
                          const FMurimWorldEnvironmentSnapshot& Snapshot, const FTimePhaseWeights& W,
                          const FMurimMpcParameterSnapshot& Mpc)
{
	const FWeatherBlendWeights WB = ComputeWeatherBlendWeights(Mpc);
	const float Sunbeam = FMath::Clamp(Mpc.SunbeamIntensity, 0.0f, 1.0f);
	ApplyDirectionalLight(SunLight, Snapshot.SunDirection, BuildSunDriveParams(W, WB, Sunbeam));

	const float MoonWeatherScale = FMath::Lerp(1.0f, 0.50f, WB.EffectiveLightAlpha);
	FDirLightDriveParams MoonParams;
	MoonParams.Color = FLinearColor(0.84f, 0.90f, 1.00f, 1.0f);
	MoonParams.Intensity = 1.54f * W.Night * MoonWeatherScale;
	MoonParams.SpecularScale = 3.00f;
	MoonParams.VolumetricScatteringIntensity = 0.0f;
	MoonParams.MinUpZ = (W.Night > 0.001f) ? 0.44f : -1.0f; // [26.1, 32.7] deg elevation for crisp water specular
	MoonParams.MaxUpZ = (W.Night > 0.001f) ? 0.54f : 1.0f;
	MoonParams.bAllowAtmosphereSunLight = false;
	MoonParams.LightSourceAngle = 1.8f;
	ApplyDirectionalLight(MoonLight, Snapshot.MoonDirection, MoonParams);
}

void DriveSkyLight(ASkyLight* SkyLightActor, const FTimePhaseWeights& W, const FWeatherBlendWeights& WB)
{
	USkyLightComponent* SkyComp = SkyLightActor ? SkyLightActor->GetLightComponent() : nullptr;
	if (!SkyComp)
	{
		return;
	}
	const float ClearSkyInt = 0.92f * W.Day + 1.25f * W.Dawn + 1.15f * W.Dusk + 0.27f * W.Night;
	const FLinearColor ClearSkyCol =
	    FLinearColor(0.72f, 0.82f, 0.96f, 1.0f) * W.Day + FLinearColor(0.62f, 0.74f, 0.96f, 1.0f) * W.Dawn +
	    FLinearColor(0.56f, 0.68f, 0.94f, 1.0f) * W.Dusk + FLinearColor(0.56f, 0.62f, 0.72f, 1.0f) * W.Night;

	const float DayOvercastInt = 3.45f * WB.PlainOvercastBlend + 2.75f * WB.RainBlend + 1.50f * WB.SnowBlend;
	const FLinearColor DayOvercastCol = FLinearColor(0.85f, 0.90f, 0.95f, 1.0f) * WB.PlainOvercastBlend +
	                                    FLinearColor(0.74f, 0.82f, 0.91f, 1.0f) * WB.RainBlend +
	                                    FLinearColor(0.86f, 0.91f, 0.98f, 1.0f) * WB.SnowBlend;

	const float OvercastSkyInt = FMath::Lerp(DayOvercastInt, 0.22f, W.Night);
	const FLinearColor OvercastSkyCol =
	    FMath::Lerp(DayOvercastCol, FLinearColor(0.42f, 0.48f, 0.58f, 1.0f), W.Night);

	const float TargetInt = FMath::Lerp(ClearSkyInt, OvercastSkyInt, WB.EffectiveLightAlpha);
	const FLinearColor TargetCol = FMath::Lerp(ClearSkyCol, OvercastSkyCol, WB.EffectiveLightAlpha);
	if (!FMath::IsNearlyEqual(SkyComp->Intensity, TargetInt, 1e-4f))
	{
		SkyComp->SetIntensity(TargetInt);
	}
	if (SkyComp->LightColor != TargetCol.ToFColor(true))
	{
		SkyComp->SetLightColor(TargetCol);
	}
}

void DriveHeightFog(AExponentialHeightFog* FogActor, const FTimePhaseWeights& W,
                    const FMurimMpcParameterSnapshot& Mpc)
{
	UExponentialHeightFogComponent* FogComp = FogActor ? FogActor->GetComponent() : nullptr;
	if (!FogComp)
	{
		return;
	}
	const FFogTargetParams Fog = ComputeFogParams(W, Mpc);
	if (!FMath::IsNearlyEqual(FogComp->FogDensity, Fog.Density, 1e-6f))
	{
		FogComp->SetFogDensity(Fog.Density);
	}
	if (!FMath::IsNearlyEqual(FogComp->StartDistance, Fog.StartDistance, 1e-2f))
	{
		FogComp->SetStartDistance(Fog.StartDistance);
	}
	if (!FMath::IsNearlyEqual(FogComp->FogMaxOpacity, Fog.MaxOpacity, 1e-4f))
	{
		FogComp->SetFogMaxOpacity(Fog.MaxOpacity);
	}
	if (!FogComp->FogInscatteringLuminance.Equals(Fog.Color, 1e-4f))
	{
		FogComp->SetFogInscatteringColor(Fog.Color);
	}

	const float EffectiveVolMist = FMath::Max(FMath::Clamp((Mpc.MistDensity - 0.05f) / 0.80f, 0.0f, 1.0f),
	                                          0.70f * FMath::Clamp(Mpc.MorningMistWeight, 0.0f, 1.0f));
	const float VolExtinction = FMath::Lerp(0.62f, 1.65f, EffectiveVolMist) * FMath::Lerp(1.0f, 1.20f, W.Twilight) *
	                            FMath::Lerp(1.0f, 0.72f, W.Night);
	if (!FMath::IsNearlyEqual(FogComp->VolumetricFogExtinctionScale, VolExtinction, 1e-4f))
	{
		FogComp->SetVolumetricFogExtinctionScale(VolExtinction);
	}
	const FColor VolAlbedo = Fog.Color.ToFColor(true);
	if (FogComp->VolumetricFogAlbedo != VolAlbedo)
	{
		FogComp->SetVolumetricFogAlbedo(VolAlbedo);
	}

	const bool bIsWinter = (FMath::RoundToInt(Mpc.SeasonIndex) == static_cast<int32>(EMurimSeason::Winter));
	const float PrecipW = FMath::Clamp(Mpc.RainIntensity + Mpc.SnowIntensity, 0.0f, 1.0f);
	const float SecondaryFactor = (!bIsWinter) ? (W.Day * (1.0f - PrecipW)) : 0.0f;
	FExponentialHeightFogData TargetSecondFog;
	TargetSecondFog.FogDensity = 0.0060f * SecondaryFactor;
	TargetSecondFog.FogHeightFalloff = 0.045f;
	TargetSecondFog.FogHeightOffset = 1400.0f * SecondaryFactor;
	if (!FMath::IsNearlyEqual(FogComp->SecondFogData.FogDensity, TargetSecondFog.FogDensity, 1e-6f) ||
	    !FMath::IsNearlyEqual(FogComp->SecondFogData.FogHeightFalloff, TargetSecondFog.FogHeightFalloff, 1e-5f) ||
	    !FMath::IsNearlyEqual(FogComp->SecondFogData.FogHeightOffset, TargetSecondFog.FogHeightOffset, 1e-2f))
	{
		FogComp->SetSecondFogData(TargetSecondFog);
	}
}

const FName& GetVfxSceneTag(int32 SlotIdx)
{
	static const FName* const VfxTags[8] = {
	    &MurimSceneTags::ValleyMistVfx,
	    &MurimSceneTags::RainVfx,
	    &MurimSceneTags::SnowVfx,
	    &MurimSceneTags::AutumnLeavesVfx,
	    &MurimSceneTags::BlossomPetalsVfx,
	    &MurimSceneTags::SunlitMotesVfx,
	    &MurimSceneTags::FirefliesVfx,
	    &MurimSceneTags::WindGustVfx,
	};
	return *VfxTags[SlotIdx];
}

float GetVfxSpawnRateForSlot(int32 SlotIdx, const FMurimMpcParameterSnapshot& Mpc)
{
	switch (SlotIdx)
	{
	case 0:
		return ComputeCombinedValleyMistRate(Mpc);
	case 1:
		return Mpc.RainIntensity;
	case 2:
		return Mpc.SnowIntensity;
	case 3:
		return Mpc.AutumnLeafFallActive;
	case 4:
		return Mpc.BlossomPetalWeight;
	case 5:
		return Mpc.SunlitMoteWeight;
	case 6:
		return Mpc.FireflyWeight;
	default:
		return Mpc.WindGustStrength;
	}
}
} // namespace

bool UMurimTimeWeatherSubsystem::ShouldCreateSubsystem(UObject* Outer) const
{
	const UWorld* World = Cast<UWorld>(Outer);
	return World != nullptr && World->IsGameWorld();
}

void UMurimTimeWeatherSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);

	UMurimConfigFileLoader::LoadClockConfig(ClockConfig);
	UMurimConfigFileLoader::LoadWeatherConfig(WeatherConfig);
	ActiveWorldSeed = WeatherConfig.DefaultWorldSeed;

	ClockModel.Configure(ClockConfig);
	WeatherModel.Configure(WeatherConfig, ActiveWorldSeed);

	const FString PackageName = FPackageName::ObjectPathToPackageName(FString(MurimAssetPaths::MpcWorldState));
	if (FPackageName::DoesPackageExist(PackageName))
	{
		CachedMpcAsset = LoadObject<UMaterialParameterCollection>(nullptr, MurimAssetPaths::MpcWorldState);
	}

	FocusDeactivatedHandle = FCoreDelegates::ApplicationWillDeactivateDelegate.AddUObject(
	    this, &UMurimTimeWeatherSubsystem::HandleApplicationDeactivated);

	EnterTitleScreen();
}

void UMurimTimeWeatherSubsystem::ResetCachedSceneBindings(bool bResetDirtyCounter)
{
	CachedCanopyShaftsActor.Reset();
	for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
	{
		CachedVfxComps[Idx].Reset();
		CachedVfxState[Idx] = FVfxPushCache{};
	}
	CachedLocalFogVolumes.Reset();
	CachedLocalFogState = FLocalFogCacheState{};
	if (bResetDirtyCounter)
	{
		LocalFogDirtyUpdateCount = 0;
	}
}

void UMurimTimeWeatherSubsystem::Deinitialize()
{
	FCoreDelegates::ApplicationWillDeactivateDelegate.Remove(FocusDeactivatedHandle);
	FocusDeactivatedHandle.Reset();

	CachedMpcInstance = nullptr;
	CachedMpcAsset = nullptr;
	bHasPushedMpcSnapshot = false;
	bOutputsUpToDate = false;
	CachedSunLight.Reset();
	CachedMoonLight.Reset();
	CachedSkyLight.Reset();
	CachedHeightFog.Reset();
	CachedCameraRig.Reset();
	ResetCachedSceneBindings(true);

	Super::Deinitialize();
}

void UMurimTimeWeatherSubsystem::OnWorldBeginPlay(UWorld& InWorld)
{
	Super::OnWorldBeginPlay(InWorld);
	ResolveWorldBindings();
	RefreshSnapshotsAndOutputs();
}

void UMurimTimeWeatherSubsystem::ResolveWorldBindings()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	if (CachedMpcAsset)
	{
		CachedMpcInstance = World->GetParameterCollectionInstance(CachedMpcAsset);
		bHasPushedMpcSnapshot = false;
	}
	bOutputsUpToDate = false;
	ResetCachedSceneBindings(false);

	for (TActorIterator<AActor> It(World); It; ++It)
	{
		BindWorldActor(*It);
	}

	if (!CachedCameraRig.IsValid())
	{
		if (const AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			CachedCameraRig = GM->GetCameraRig();
		}
	}
}

void UMurimTimeWeatherSubsystem::BindWorldActor(AActor* Actor)
{
	if (!Actor)
	{
		return;
	}
	if (Actor->ActorHasTag(MurimSceneTags::SunLight)) { CachedSunLight = Cast<ADirectionalLight>(Actor); return; }
	if (Actor->ActorHasTag(MurimSceneTags::MoonLight)) { CachedMoonLight = Cast<ADirectionalLight>(Actor); return; }
	if (Actor->ActorHasTag(MurimSceneTags::HeightFog)) { CachedHeightFog = Cast<AExponentialHeightFog>(Actor); return; }
	if (Actor->ActorHasTag(MurimSceneTags::LocalFog))
	{
		if (ULocalFogVolumeComponent* LocalFogComp = Actor->FindComponentByClass<ULocalFogVolumeComponent>())
		{
			CachedLocalFogVolumes.AddUnique(LocalFogComp);
		}
		return;
	}
	if (Actor->ActorHasTag(MurimSceneTags::CanopyShafts)) { CachedCanopyShaftsActor = Actor; return; }
	if (ASkyLight* SkyLight = Cast<ASkyLight>(Actor)) { CachedSkyLight = SkyLight; return; }
	if (AMurimCameraRig* Rig = Cast<AMurimCameraRig>(Actor)) { CachedCameraRig = Rig; return; }

	for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
	{
		if (Actor->ActorHasTag(GetVfxSceneTag(Idx)))
		{
			CachedVfxComps[Idx] = Actor->FindComponentByClass<UNiagaraComponent>();
			CachedVfxState[Idx] = FVfxPushCache{};
			return;
		}
	}
}

void UMurimTimeWeatherSubsystem::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (bTitleScreenMode)
	{
		return;
	}

	const uint64 TicksAdvanced = ClockModel.Step(static_cast<double>(DeltaTime));
	if (TicksAdvanced == 0 && bOutputsUpToDate)
	{
		UpdateFrustumTrackedVfxLocations();
		return;
	}

	WeatherModel.Update(ClockModel, TicksAdvanced);
	RefreshSnapshotsAndOutputs();

	if (TicksAdvanced > 0)
	{
		TimeWeatherChangedDelegate.Broadcast();
	}
}

TStatId UMurimTimeWeatherSubsystem::GetStatId() const
{
	RETURN_QUICK_DECLARE_CYCLE_STAT(UMurimTimeWeatherSubsystem, STATGROUP_Tickables);
}

void UMurimTimeWeatherSubsystem::EnterTitleScreen()
{
	bTitleScreenMode = true;
	bMenuOpen = false;
	bPausedBeforeMenu = false;
	ClockModel.ConfigureForTitleScreen();
	WeatherModel.ConfigureForTitleScreen(ClockModel);
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::StartNewSession(uint64 WorldSeedOverride)
{
	bTitleScreenMode = false;
	bMenuOpen = false;
	bPausedBeforeMenu = false;

	if (WorldSeedOverride != 0ULL)
	{
		ActiveWorldSeed = WorldSeedOverride;
	}
	else if (bHasForcedSeed)
	{
		ActiveWorldSeed = ForcedSeedValue;
	}
	else
	{
		ActiveWorldSeed = WeatherConfig.DefaultWorldSeed;
	}

	ClockModel.ResetToSessionStart();
	WeatherModel.ResetToSessionStart(ActiveWorldSeed);
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::TogglePause()
{
	if (bTitleScreenMode)
	{
		return;
	}
	ClockModel.TogglePause();
	WeatherModel.Update(ClockModel, 0);
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::SetPaused(bool bInPaused)
{
	if (bTitleScreenMode)
	{
		return;
	}
	ClockModel.SetPaused(bInPaused);
	WeatherModel.Update(ClockModel, 0);
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::SetSpeed(EMurimClockSpeed NewSpeed)
{
	if (bTitleScreenMode)
	{
		return;
	}
	ClockModel.SetSpeed(NewSpeed);
	WeatherModel.Update(ClockModel, 0);
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::PauseForSystemMenu()
{
	if (bTitleScreenMode || bMenuOpen)
	{
		return;
	}
	bPausedBeforeMenu = ClockModel.IsPaused();
	bMenuOpen = true;
	ClockModel.SetPaused(true);
	WeatherModel.Update(ClockModel, 0);
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::RestoreFromSystemMenu()
{
	if (!bMenuOpen)
	{
		return;
	}
	bMenuOpen = false;
	if (!bTitleScreenMode)
	{
		ClockModel.SetPaused(bPausedBeforeMenu);
		WeatherModel.Update(ClockModel, 0);
		RefreshSnapshotsAndOutputs();
		TimeWeatherChangedDelegate.Broadcast();
	}
}

void UMurimTimeWeatherSubsystem::HandleApplicationFocusLost()
{
	if (bTitleScreenMode)
	{
		return;
	}
	bPausedBeforeMenu = true;
	ClockModel.SetPaused(true);
	WeatherModel.Update(ClockModel, 0);
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

#if !UE_BUILD_SHIPPING
void UMurimTimeWeatherSubsystem::SetForcedSeed(uint64 InForcedSeed)
{
	bHasForcedSeed = true;
	ForcedSeedValue = InForcedSeed;
	ActiveWorldSeed = InForcedSeed;
}

void UMurimTimeWeatherSubsystem::ClearForcedSeed()
{
	bHasForcedSeed = false;
	ActiveWorldSeed = WeatherConfig.DefaultWorldSeed;
}

void UMurimTimeWeatherSubsystem::AdvanceTimeTicks(uint64 TicksToAdvance)
{
	const bool bWasPaused = ClockModel.IsPaused();
	if (bWasPaused || TicksToAdvance == 0)
	{
		return;
	}
	const double StepSec =
	    ClockConfig.BaseTickSeconds / static_cast<double>(FMath::Max(1, ClockModel.GetSpeedMultiplier()));
	for (uint64 Idx = 0; Idx < TicksToAdvance; ++Idx)
	{
		const uint64 Stepped = ClockModel.Step(StepSec);
		WeatherModel.Update(ClockModel, Stepped);
	}
	RefreshSnapshotsAndOutputs();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::ForceClockState(int32 Year, EMurimSeason Season, int32 DayOfSeason, int32 TickInDay)
{
	FMurimClockConfig OverrideCfg = ClockConfig;
	OverrideCfg.InitialYear = FMath::Clamp(Year, 1, 9999);
	OverrideCfg.InitialSeasonIndex = static_cast<int32>(Season);
	OverrideCfg.InitialDayOfSeason = FMath::Clamp(DayOfSeason, 1, ClockConfig.DaysPerSeason);
	OverrideCfg.InitialTickInDay = FMath::Clamp(TickInDay, 0, ClockConfig.TicksPerGameDay - 1);

	const bool bKeepPaused = ClockModel.IsPaused();
	const EMurimClockSpeed KeepSpeed = ClockModel.GetLastActiveSpeed();
	ClockModel.Configure(OverrideCfg);
	ClockModel.SetSpeed(KeepSpeed);
	ClockModel.SetPaused(bKeepPaused);
	WeatherModel.SyncAfterClockOverride(ClockModel);
	RefreshSnapshotsAndOutputs();
	DeactivateInactiveWeatherVfx();
	TimeWeatherChangedDelegate.Broadcast();
}

void UMurimTimeWeatherSubsystem::ForceWeather(EMurimWeatherState TargetState, bool bImmediate)
{
	if (bImmediate)
	{
		WeatherModel.ForceWeatherImmediate(TargetState);
		WeatherModel.SyncAfterClockOverride(ClockModel);
	}
	else
	{
		WeatherModel.ForceWeatherTransition(TargetState);
		WeatherModel.Update(ClockModel, 0);
	}
	RefreshSnapshotsAndOutputs();
	if (bImmediate)
	{
		DeactivateInactiveWeatherVfx();
	}
	TimeWeatherChangedDelegate.Broadcast();
}

UNiagaraComponent* UMurimTimeWeatherSubsystem::GetBoundVfxComponent(FName SceneTag) const
{
	for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
	{
		if (SceneTag == GetVfxSceneTag(Idx))
		{
			return CachedVfxComps[Idx].Get();
		}
	}
	return nullptr;
}
#endif

void UMurimTimeWeatherSubsystem::RefreshSnapshotsAndOutputs()
{
	BuildMpcSnapshot();
	PushSnapshotToMpc();
	UpdateLightingAndVfx();
	bOutputsUpToDate = true;
}

void UMurimTimeWeatherSubsystem::BuildMpcSnapshot()
{
	const FMurimWorldEnvironmentSnapshot& S = WeatherModel.GetSnapshot();
	CachedMpcSnapshot.TimeOfDay01 = static_cast<float>(S.TimeOfDay01);
	CachedMpcSnapshot.SeasonIndex = static_cast<float>(S.SeasonIndex);
	CachedMpcSnapshot.SeasonProgress = static_cast<float>(S.SeasonProgress);
	CachedMpcSnapshot.Wetness = static_cast<float>(S.Wetness);
	CachedMpcSnapshot.SnowCover = static_cast<float>(S.SnowCover);
	CachedMpcSnapshot.FrostLevel = static_cast<float>(S.FrostLevel);
	CachedMpcSnapshot.MistDensity = static_cast<float>(S.MistDensity);
	CachedMpcSnapshot.CloudCoverage = static_cast<float>(S.CloudCoverage);
	CachedMpcSnapshot.WindStrength = static_cast<float>(S.WindStrength);
	CachedMpcSnapshot.WindTime = static_cast<float>(S.WindTime);
	CachedMpcSnapshot.DeciduousBareness = static_cast<float>(S.DeciduousBareness);
	CachedMpcSnapshot.SpringBlossomWeight = static_cast<float>(S.SpringBlossomWeight);
	CachedMpcSnapshot.RainIntensity = static_cast<float>(S.RainIntensity);
	CachedMpcSnapshot.SnowIntensity = static_cast<float>(S.SnowIntensity);
	CachedMpcSnapshot.AutumnLeafFallActive = static_cast<float>(S.AutumnLeafFallActive);
	CachedMpcSnapshot.SimulationPaused = S.bSimulationPaused ? 1.0f : 0.0f;
	CachedMpcSnapshot.PuddleFill = static_cast<float>(S.PuddleFill);
	CachedMpcSnapshot.MorningMistWeight = static_cast<float>(S.MorningMistWeight);
	CachedMpcSnapshot.SunbeamIntensity = static_cast<float>(S.SunbeamIntensity);
	CachedMpcSnapshot.WarmFloraActivity = static_cast<float>(S.WarmFloraActivity);
	CachedMpcSnapshot.WarmFloraYellowing = static_cast<float>(S.WarmFloraYellowing);
	CachedMpcSnapshot.BlossomPetalWeight = static_cast<float>(S.BlossomPetalWeight);
	CachedMpcSnapshot.SunlitMoteWeight = static_cast<float>(S.SunlitMoteWeight);
	CachedMpcSnapshot.FireflyWeight = static_cast<float>(S.FireflyWeight);
	CachedMpcSnapshot.WindGustStrength = static_cast<float>(S.WindGustStrength);

	CachedMpcSnapshot.WindDirection =
	    FLinearColor(static_cast<float>(S.WindDirection.X), static_cast<float>(S.WindDirection.Y), 0.0f, 0.0f);
	CachedMpcSnapshot.SunDirection = ToLinearColor(S.SunDirection);
	CachedMpcSnapshot.MoonDirection = ToLinearColor(S.MoonDirection);
	CachedMpcSnapshot.SeasonalFoliageTint = FLinearColor(S.SeasonalFoliageTint.R, S.SeasonalFoliageTint.G,
	                                                     S.SeasonalFoliageTint.B, S.SeasonalFoliageTint.A);
}

void UMurimTimeWeatherSubsystem::PushSnapshotToMpc()
{
	UMaterialParameterCollectionInstance* Mpc = CachedMpcInstance;
	if (!Mpc)
	{
		return;
	}

	const bool bForce = !bHasPushedMpcSnapshot;
	struct FMpcScalarEntry
	{
		const FName* ParamName;
		float NewVal;
		float* CachedVal;
	};
	const FMpcScalarEntry ScalarEntries[] = {
	    {&MurimMpcParams::TimeOfDay01, CachedMpcSnapshot.TimeOfDay01, &LastPushedMpcSnapshot.TimeOfDay01},
	    {&MurimMpcParams::SeasonIndex, CachedMpcSnapshot.SeasonIndex, &LastPushedMpcSnapshot.SeasonIndex},
	    {&MurimMpcParams::SeasonProgress, CachedMpcSnapshot.SeasonProgress, &LastPushedMpcSnapshot.SeasonProgress},
	    {&MurimMpcParams::Wetness, CachedMpcSnapshot.Wetness, &LastPushedMpcSnapshot.Wetness},
	    {&MurimMpcParams::SnowCover, CachedMpcSnapshot.SnowCover, &LastPushedMpcSnapshot.SnowCover},
	    {&MurimMpcParams::FrostLevel, CachedMpcSnapshot.FrostLevel, &LastPushedMpcSnapshot.FrostLevel},
	    {&MurimMpcParams::MistDensity, CachedMpcSnapshot.MistDensity, &LastPushedMpcSnapshot.MistDensity},
	    {&MurimMpcParams::CloudCoverage, CachedMpcSnapshot.CloudCoverage, &LastPushedMpcSnapshot.CloudCoverage},
	    {&MurimMpcParams::WindStrength, CachedMpcSnapshot.WindStrength, &LastPushedMpcSnapshot.WindStrength},
	    {&MurimMpcParams::WindTime, CachedMpcSnapshot.WindTime, &LastPushedMpcSnapshot.WindTime},
	    {&MurimMpcParams::DeciduousBareness, CachedMpcSnapshot.DeciduousBareness, &LastPushedMpcSnapshot.DeciduousBareness},
	    {&MurimMpcParams::SpringBlossomWeight, CachedMpcSnapshot.SpringBlossomWeight, &LastPushedMpcSnapshot.SpringBlossomWeight},
	    {&MurimMpcParams::RainIntensity, CachedMpcSnapshot.RainIntensity, &LastPushedMpcSnapshot.RainIntensity},
	    {&MurimMpcParams::SnowIntensity, CachedMpcSnapshot.SnowIntensity, &LastPushedMpcSnapshot.SnowIntensity},
	    {&MurimMpcParams::AutumnLeafFallActive, CachedMpcSnapshot.AutumnLeafFallActive, &LastPushedMpcSnapshot.AutumnLeafFallActive},
	    {&MurimMpcParams::SimulationPaused, CachedMpcSnapshot.SimulationPaused, &LastPushedMpcSnapshot.SimulationPaused},
	    {&MurimMpcParams::PuddleFill, CachedMpcSnapshot.PuddleFill, &LastPushedMpcSnapshot.PuddleFill},
	    {&MurimMpcParams::MorningMistWeight, CachedMpcSnapshot.MorningMistWeight, &LastPushedMpcSnapshot.MorningMistWeight},
	    {&MurimMpcParams::SunbeamIntensity, CachedMpcSnapshot.SunbeamIntensity, &LastPushedMpcSnapshot.SunbeamIntensity},
	    {&MurimMpcParams::WarmFloraActivity, CachedMpcSnapshot.WarmFloraActivity, &LastPushedMpcSnapshot.WarmFloraActivity},
	    {&MurimMpcParams::WarmFloraYellowing, CachedMpcSnapshot.WarmFloraYellowing, &LastPushedMpcSnapshot.WarmFloraYellowing},
	    {&MurimMpcParams::BlossomPetalWeight, CachedMpcSnapshot.BlossomPetalWeight, &LastPushedMpcSnapshot.BlossomPetalWeight},
	    {&MurimMpcParams::SunlitMoteWeight, CachedMpcSnapshot.SunlitMoteWeight, &LastPushedMpcSnapshot.SunlitMoteWeight},
	    {&MurimMpcParams::FireflyWeight, CachedMpcSnapshot.FireflyWeight, &LastPushedMpcSnapshot.FireflyWeight},
	    {&MurimMpcParams::WindGustStrength, CachedMpcSnapshot.WindGustStrength, &LastPushedMpcSnapshot.WindGustStrength},
	};
	for (const FMpcScalarEntry& Entry : ScalarEntries)
	{
		SetMpcScalarIfChanged(Mpc, *Entry.ParamName, Entry.NewVal, *Entry.CachedVal, bForce);
	}

	SetMpcVectorIfChanged(Mpc, MurimMpcParams::WindDirection, CachedMpcSnapshot.WindDirection,
	                      LastPushedMpcSnapshot.WindDirection, bForce);
	SetMpcVectorIfChanged(Mpc, MurimMpcParams::SunDirection, CachedMpcSnapshot.SunDirection,
	                      LastPushedMpcSnapshot.SunDirection, bForce);
	SetMpcVectorIfChanged(Mpc, MurimMpcParams::MoonDirection, CachedMpcSnapshot.MoonDirection,
	                      LastPushedMpcSnapshot.MoonDirection, bForce);
	SetMpcVectorIfChanged(Mpc, MurimMpcParams::SeasonalFoliageTint, CachedMpcSnapshot.SeasonalFoliageTint,
	                      LastPushedMpcSnapshot.SeasonalFoliageTint, bForce);
	bHasPushedMpcSnapshot = true;
}

namespace
{
void UpdateCanopyShaftsTransform(AActor* CanopyActor, const FMurimVec3& RawSunDir, bool bShowShafts)
{
	if (!CanopyActor)
	{
		return;
	}
	const bool bShouldHide = !bShowShafts;
	if (CanopyActor->IsHidden() != bShouldHide)
	{
		CanopyActor->SetActorHiddenInGame(bShouldHide);
	}
	const FVector SunDir = ToSafeNormalVector(RawSunDir);
	const FRotator TargetShaftRot = (-SunDir).Rotation();
	if (!CanopyActor->GetActorRotation().Equals(TargetShaftRot, 1e-4f))
	{
		CanopyActor->SetActorRotation(TargetShaftRot);
	}
}
} // namespace

void UMurimTimeWeatherSubsystem::UpdateFrustumTrackedVfxLocations()
{
	const AMurimCameraRig* Rig = ResolveCameraRigCached();
	if (!Rig)
	{
		return;
	}
	const FMurimCameraPose& Pose = Rig->GetPose();
	const FVector FocusLoc(Pose.FocusXCm, Pose.FocusYCm, Pose.FocusZCm);
	const FVector EyeLoc = Rig->GetEyeWorldLocation();
	const FVector FrustumMidXY(FMath::Lerp(FocusLoc.X, EyeLoc.X, 0.25), FMath::Lerp(FocusLoc.Y, EyeLoc.Y, 0.25),
	                           FocusLoc.Z);
	const double PrecipAltCm = FMath::Clamp(Pose.ArmLengthCm * 0.16, 1100.0, 2200.0);

	// Keep ValleyMist anchored to valley/mid-slope strata, BlossomPetals to flowering groves,
	// SunlitMotes to sunlit woodland groves, and Fireflies to stream/pool/bamboo corridors;
	// track frustum for precipitation, autumn leaves, and wind gusts.
	UpdateVfxLocation(CachedVfxComps[static_cast<int32>(EVfxSlot::Rain)].Get(),
	                  FVector(FocusLoc.X, FocusLoc.Y, FocusLoc.Z + 2400.0));
	UpdateVfxLocation(CachedVfxComps[static_cast<int32>(EVfxSlot::Snow)].Get(),
	                  FVector(FrustumMidXY.X, FrustumMidXY.Y, FocusLoc.Z + PrecipAltCm));
	UpdateVfxLocation(CachedVfxComps[static_cast<int32>(EVfxSlot::AutumnLeaves)].Get(),
	                  FVector(FrustumMidXY.X, FrustumMidXY.Y, FocusLoc.Z + PrecipAltCm));
	UpdateVfxLocation(CachedVfxComps[static_cast<int32>(EVfxSlot::WindGust)].Get(),
	                  FVector(FrustumMidXY.X, FrustumMidXY.Y, FocusLoc.Z + 520.0));
}

void UMurimTimeWeatherSubsystem::UpdateLightingAndVfx()
{
	const FMurimWorldEnvironmentSnapshot& S = WeatherModel.GetSnapshot();
	const FTimePhaseWeights W = ComputeTimePhaseWeights(CachedMpcSnapshot.TimeOfDay01);
	const FWeatherBlendWeights WB = ComputeWeatherBlendWeights(CachedMpcSnapshot);

	DriveCelestialLights(CachedSunLight.Get(), CachedMoonLight.Get(), S, W, CachedMpcSnapshot);
	DriveSkyLight(CachedSkyLight.Get(), W, WB);
	DriveHeightFog(CachedHeightFog.Get(), W, CachedMpcSnapshot);
	DriveLocalFogVolumes(W.Day, W.Dawn, W.Dusk, W.Night);

	UpdateCanopyShaftsTransform(CachedCanopyShaftsActor.Get(), S.SunDirection,
	                            CachedMpcSnapshot.SunbeamIntensity > 0.05f && W.Day > 0.15f);
	UpdateFrustumTrackedVfxLocations();

	const float SimSpeed = S.bSimulationPaused
	                           ? 0.0f
	                           : static_cast<float>(FMath::Min(static_cast<double>(ClockModel.GetSpeedMultiplier()),
	                                                           MurimConfigLimits::MaxVfxVisualSpeed));
	const FVector WindVec(S.WindDirection.X * S.WindGustStrength, S.WindDirection.Y * S.WindGustStrength, 0.0);

	for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
	{
		UpdateNiagaraSystem(static_cast<EVfxSlot>(Idx), GetVfxSpawnRateForSlot(Idx, CachedMpcSnapshot), SimSpeed,
		                    WindVec);
	}
}

void UMurimTimeWeatherSubsystem::DriveLocalFogVolumes(float DayWeight, float DawnWeight, float DuskWeight,
                                                      float NightWeight)
{
	if (CachedLocalFogVolumes.IsEmpty())
	{
		return;
	}
	const float WeatherMist = FMath::Clamp((CachedMpcSnapshot.MistDensity - 0.05f) / 0.80f, 0.0f, 1.0f);
	const float MistDrive =
	    FMath::Max(WeatherMist, 0.70f * FMath::Clamp(CachedMpcSnapshot.MorningMistWeight, 0.0f, 1.0f));
	const float PhaseBoost = 1.0f + 0.55f * DawnWeight + 0.45f * DuskWeight;
	const float RadialExt =
	    (MistDrive > 0.0f)
	        ? (FMath::Lerp(0.0f, 0.0115f, MistDrive) * PhaseBoost * FMath::Lerp(1.0f, 0.55f, NightWeight))
	        : 0.0f;
	const float HeightExt = RadialExt * 0.50f;
	const FLinearColor Albedo =
	    FLinearColor(0.76f, 0.84f, 0.92f, 1.0f) * DayWeight + FLinearColor(0.92f, 0.78f, 0.66f, 1.0f) * DawnWeight +
	    FLinearColor(0.88f, 0.70f, 0.58f, 1.0f) * DuskWeight + FLinearColor(0.18f, 0.26f, 0.42f, 1.0f) * NightWeight;

	constexpr float Eps = 1e-4f;
	const bool bUnchanged = CachedLocalFogState.bValid &&
	                        FMath::IsNearlyEqual(CachedLocalFogState.RadialExtinction, RadialExt, Eps) &&
	                        FMath::IsNearlyEqual(CachedLocalFogState.HeightExtinction, HeightExt, Eps) &&
	                        FMath::IsNearlyEqual(CachedLocalFogState.Albedo.R, Albedo.R, Eps) &&
	                        FMath::IsNearlyEqual(CachedLocalFogState.Albedo.G, Albedo.G, Eps) &&
	                        FMath::IsNearlyEqual(CachedLocalFogState.Albedo.B, Albedo.B, Eps) &&
	                        FMath::IsNearlyEqual(CachedLocalFogState.Albedo.A, Albedo.A, Eps);
	if (bUnchanged)
	{
		return;
	}

	for (const TWeakObjectPtr<ULocalFogVolumeComponent>& WeakComp : CachedLocalFogVolumes)
	{
		if (ULocalFogVolumeComponent* Comp = WeakComp.Get())
		{
			Comp->RadialFogExtinction = RadialExt;
			Comp->HeightFogExtinction = HeightExt;
			Comp->FogAlbedo = Albedo;
			Comp->MarkRenderStateDirty();
		}
	}
	CachedLocalFogState.bValid = true;
	CachedLocalFogState.RadialExtinction = RadialExt;
	CachedLocalFogState.HeightExtinction = HeightExt;
	CachedLocalFogState.Albedo = Albedo;
	++LocalFogDirtyUpdateCount;
}

void UMurimTimeWeatherSubsystem::UpdateVfxLocation(UNiagaraComponent* Comp, const FVector& TargetLoc) const
{
	if (!Comp)
	{
		return;
	}
	if (AActor* Owner = Comp->GetOwner())
	{
		if (!TargetLoc.Equals(Owner->GetActorLocation(), 1.0))
		{
			Owner->SetActorLocation(TargetLoc);
		}
	}
}

AMurimCameraRig* UMurimTimeWeatherSubsystem::ResolveCameraRigCached()
{
	if (CachedCameraRig.IsValid())
	{
		return CachedCameraRig.Get();
	}
	if (const UWorld* World = GetWorld())
	{
		if (const AMurimGameMode* GM = World->GetAuthGameMode<AMurimGameMode>())
		{
			CachedCameraRig = GM->GetCameraRig();
		}
	}
	return CachedCameraRig.Get();
}

void UMurimTimeWeatherSubsystem::UpdateNiagaraSystem(EVfxSlot Slot, float SpawnRateScale, float SimSpeed,
                                                     const FVector& WindVec)
{
	const int32 SlotIdx = static_cast<int32>(Slot);
	UNiagaraComponent* Comp = CachedVfxComps[SlotIdx].Get();
	if (!Comp)
	{
		return;
	}
	FVfxPushCache& Cache = CachedVfxState[SlotIdx];
	if (!Cache.bValid || !FMath::IsNearlyEqual(Cache.SpawnRateScale, SpawnRateScale, 1e-4f))
	{
		Comp->SetVariableFloat(MurimNiagaraParams::SpawnRateScale, SpawnRateScale);
		Cache.SpawnRateScale = SpawnRateScale;
	}
	if (!Cache.bValid || !FMath::IsNearlyEqual(Cache.SimSpeed, SimSpeed, 1e-4f))
	{
		Comp->SetVariableFloat(MurimNiagaraParams::SimulationSpeed, SimSpeed);
		Cache.SimSpeed = SimSpeed;
	}
	if (!Cache.bValid || !Cache.WindVec.Equals(WindVec, 1e-4))
	{
		Comp->SetVariableVec3(MurimNiagaraParams::WindVector, WindVec);
		Cache.WindVec = WindVec;
	}
	Cache.bValid = true;
	const float TargetDilation = FMath::Max(0.0f, SimSpeed);
	if (!FMath::IsNearlyEqual(Comp->GetCustomTimeDilation(), TargetDilation, 1e-4f))
	{
		Comp->SetCustomTimeDilation(TargetDilation);
	}
	const bool bShouldPause = (SimSpeed <= 0.0f);
	if (Comp->IsPaused() != bShouldPause)
	{
		Comp->SetPaused(bShouldPause);
	}
	if (!bShouldPause && SpawnRateScale > 0.001f && !Comp->IsActive())
	{
		Comp->Activate(false);
	}
}

void UMurimTimeWeatherSubsystem::DeactivateInactiveWeatherVfx() const
{
	for (int32 Idx = 0; Idx < VfxSlotCount; ++Idx)
	{
		UNiagaraComponent* Comp = CachedVfxComps[Idx].Get();
		if (Comp && GetVfxSpawnRateForSlot(Idx, CachedMpcSnapshot) <= 0.001f)
		{
			Comp->DeactivateImmediate();
		}
	}
}

void UMurimTimeWeatherSubsystem::HandleApplicationDeactivated()
{
	HandleApplicationFocusLost();
}
